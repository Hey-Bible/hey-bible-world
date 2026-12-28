import { copyFile, cp, mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { parse } from 'yaml';
import { z } from 'zod';
import { ifExists } from '../files.js';

/** Where the repository lives. Links that leave the journal folder point here. */
export const REPO_URL = 'https://github.com/Hey-Bible/hey-bible-world';
/** Where GitHub Pages serves the site, unless the caller passes another address. */
export const SITE_URL = 'https://hey-bible.github.io/hey-bible-world/';

const ENTRY_NAME = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.md$/;
const STATUS_LABELS = { 'not-started': 'Not started', 'in-progress': 'In progress', done: 'Done' } as const;
const COUNTED = ['people', 'places', 'events'] as const;
const NODE_MODULES = join(import.meta.dir, '..', '..', 'node_modules');
const FONTS = [
  { name: 'fredoka', folder: join(NODE_MODULES, '@fontsource-variable', 'fredoka') },
  { name: 'nunito', folder: join(NODE_MODULES, '@fontsource-variable', 'nunito') },
];
const ICON =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Ccircle cx='32' cy='32' r='32' fill='%23f3e8d6'/%3E%3Cpath d='M32 8l6 18 18 6-18 6-6 18-6-18-18-6 18-6z' fill='%23a4573e'/%3E%3C/svg%3E";

const ProgressSchema = z.strictObject({
  milestone: z.string().min(1),
  now: z.string().min(1),
  parts: z
    .array(
      z.strictObject({
        name: z.string().min(1),
        goal: z.string().min(1),
        status: z.enum(['not-started', 'in-progress', 'done']),
        note: z.string().min(1),
        entry: z.string().optional(),
      }),
    )
    .min(1),
});

/** The contents of `site/progress.yaml`: how far the first milestone has come. */
export type Progress = z.infer<typeof ProgressSchema>;

/** One journal entry, read from `journal/<slug>.md`. */
export interface Entry {
  slug: string;
  /** The day in the file name, as YYYY-MM-DD. */
  date: string;
  title: string;
  /** The first paragraph of the first section, as plain text. */
  summary: string;
  /** The first picture in the entry. `src` is relative to the journal folder. */
  picture?: { src: string; alt: string };
  /** Everything below the title, as HTML with its links pointed at the site. */
  html: string;
}

export interface BuildOptions {
  /** The repository checkout to read. */
  root: string;
  /** The folder to write the site into. */
  out: string;
  /** The address the site will be served at, used for sharing previews. */
  siteUrl?: string;
}

const escapeHtml = (text: string): string =>
  text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/** The text of a piece of HTML, with its tags removed and its entities decoded. */
function plainText(html: string): string {
  return html
    .replace(/<[^>]+>/g, '')
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&#x27;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Where a link written for GitHub points on the site. The Markdown files sit one folder below the
 * repository root, so `../` leaves the site for the repository, and a neighboring `.md` file is a page.
 */
export function siteTarget(target: string): string {
  if (/^[a-z][a-z0-9+.-]*:/i.test(target) || target.startsWith('#')) return target;
  if (target.startsWith('../')) return `${REPO_URL}/blob/main/${target.slice(3)}`;
  const hash = target.indexOf('#');
  const file = hash === -1 ? target : target.slice(0, hash);
  const anchor = hash === -1 ? '' : target.slice(hash);
  // The home page lists the entries but does not show the index's other sections.
  if (file === 'README.md') return anchor === '' ? '../#journal' : `${REPO_URL}/blob/main/journal/README.md${anchor}`;
  if (file.endsWith('.md')) return `${file.slice(0, -3)}.html${anchor}`;
  return target;
}

/** Renders Markdown written for GitHub as HTML for the site. */
function markdown(text: string): string {
  return Bun.markdown
    .html(text, { headings: { ids: true } })
    .replace(/\b(href|src)="([^"]*)"/g, (_whole, attribute: string, target: string) => `${attribute}="${siteTarget(target)}"`)
    .replace(/<img /g, '<img loading="lazy" decoding="async" ');
}

/** The first paragraph under the first `##` heading, which says what the entry is about. */
function summaryOf(body: string): string {
  const blocks = body.split(/\n{2,}/).map((block) => block.trim());
  const firstSection = blocks.findIndex((block) => block.startsWith('## '));
  if (firstSection === -1) return '';
  const paragraph = blocks.slice(firstSection + 1).find((block) => !/^(#|[-*] |!\[|\||>|\d+\. )/.test(block));
  return paragraph === undefined ? '' : plainText(Bun.markdown.html(paragraph));
}

/** Reads one entry from the text of `journal/<name>`. */
export function parseEntry(name: string, text: string): Entry {
  const lines = text.split('\n');
  const title = /^# (.+)$/.exec(lines[0] ?? '')?.[1];
  if (title === undefined) throw new Error(`journal/${name} must start with a "# Title" line.`);

  const slug = name.replace(/\.md$/, '');
  const body = lines.slice(1).join('\n');
  const picture = /!\[([^\]]*)\]\(([^)\s]+)\)/.exec(body);
  return {
    slug,
    date: slug.slice(0, 10),
    title: title.trim(),
    summary: summaryOf(body),
    html: markdown(body),
    ...(picture ? { picture: { alt: picture[1] ?? '', src: picture[2] ?? '' } } : {}),
  };
}

/** Reads every entry, in the order of the table in `journal/README.md`: oldest first. */
export async function loadEntries(root: string): Promise<Entry[]> {
  const journal = join(root, 'journal');
  const index = await readFile(join(journal, 'README.md'), 'utf8');
  const listed = [...new Set([...index.matchAll(/\]\((\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.md)\)/g)].map((match) => match[1] ?? ''))];
  const unlisted = (await readdir(journal)).filter((name) => ENTRY_NAME.test(name) && !listed.includes(name));
  if (unlisted.length > 0) throw new Error(`journal/README.md does not list ${unlisted.join(', ')}.`);
  return Promise.all(listed.map(async (name) => parseEntry(name, await readFile(join(journal, name), 'utf8'))));
}

/** Reads `site/progress.yaml`, refusing a shape the site cannot draw or an entry that does not exist. */
export function parseProgress(text: string, slugs: string[]): Progress {
  const result = ProgressSchema.safeParse(parse(text));
  if (!result.success) throw new Error(`site/progress.yaml is not valid:\n${z.prettifyError(result.error)}`);

  const missing = result.data.parts.flatMap((part) => (part.entry === undefined || slugs.includes(part.entry) ? [] : [part.entry]));
  if (missing.length > 0) throw new Error(`site/progress.yaml names journal entries that do not exist: ${missing.join(', ')}.`);
  return result.data;
}

/** How many people, places and events the data holds, counted from the files. */
async function countData(root: string): Promise<{ label: string; count: number }[]> {
  return Promise.all(
    COUNTED.map(async (label) => {
      // A missing folder just means none of that kind yet.
      const names = (await ifExists(readdir(join(root, 'data', label)))) ?? [];
      return { label, count: names.filter((name) => name.endsWith('.yaml')).length };
    }),
  );
}

function longDate(date: string): string {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', year: 'numeric', month: 'long', day: 'numeric' });
}

interface Page {
  title: string;
  description: string;
  /** The page's path from the site root, empty for the home page. */
  path: string;
  /** The picture shown when the page is shared, as a path from the site root. */
  image?: string;
  main: string;
}

function page({ title, description, path, image, main }: Page, siteUrl: string): string {
  const home = path.includes('/') ? '../' : '';
  const url = escapeHtml(siteUrl + path);
  const sharing = image === undefined
    ? '<meta name="twitter:card" content="summary">'
    : `<meta property="og:image" content="${escapeHtml(siteUrl + image)}">\n<meta name="twitter:card" content="summary_large_image">`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(title)}</title>
<meta name="description" content="${escapeHtml(description)}">
<link rel="canonical" href="${url}">
<meta property="og:site_name" content="Hey Bible World">
<meta property="og:type" content="${path === '' ? 'website' : 'article'}">
<meta property="og:title" content="${escapeHtml(title)}">
<meta property="og:description" content="${escapeHtml(description)}">
<meta property="og:url" content="${url}">
${sharing}
<link rel="icon" href="${ICON}">
<link rel="stylesheet" href="${home}style.css">
</head>
<body>
<header class="top">
<a class="wordmark" href="${home === '' ? './' : home}">Hey Bible World</a>
<nav aria-label="Site"><a href="${home}#progress">Progress</a><a href="${home}#journal">Journal</a><a href="${REPO_URL}">GitHub</a></nav>
</header>
<main>
${main}
</main>
<footer class="foot">
<p>Hey Bible World is part of <a href="https://heybible.org">Hey Bible</a>. The code is under the <a href="${REPO_URL}/blob/main/LICENSE">MIT license</a> and the data under <a href="${REPO_URL}/blob/main/data/LICENSE">CC BY-SA 4.0</a>. This site is built from the <a href="${REPO_URL}/tree/main/journal">journal folder</a> of the repository.</p>
</footer>
</body>
</html>
`;
}

function progressSection(progress: Progress, entries: Entry[], counts: { label: string; count: number }[]): string {
  const done = progress.parts.filter((part) => part.status === 'done').length;
  const standing = `${done} of ${progress.parts.length} parts done`;
  const parts = progress.parts.map((part) => {
    const entry = entries.find((candidate) => candidate.slug === part.entry);
    const more = entry === undefined ? '' : `\n<p class="more"><a href="journal/${entry.slug}.html">Read “${escapeHtml(entry.title)}”</a></p>`;
    return `<li class="sticker">
<header><h3>${escapeHtml(part.name)}</h3><span class="pill ${part.status}">${STATUS_LABELS[part.status]}</span></header>
<p class="goal">${escapeHtml(part.goal)}</p>
<p>${escapeHtml(part.note)}</p>${more}
</li>`;
  });
  const tallies = [...counts, { label: 'journal entries', count: entries.length }];
  return `<section id="progress">
<h2>Where it stands</h2>
<p class="standing">First milestone: <strong>${escapeHtml(progress.milestone)}</strong>. ${standing}.</p>
<div class="meter" role="img" aria-label="${standing}">${progress.parts.map((part) => `<span class="${part.status}"></span>`).join('')}</div>
<ol class="parts">
${parts.join('\n')}
</ol>
<p class="now"><strong>Now:</strong> ${escapeHtml(progress.now)}</p>
<ul class="counts">${tallies.map(({ label, count }) => `<li><b>${count}</b> ${label}</li>`).join('')}</ul>
</section>`;
}

function journalSection(entries: Entry[]): string {
  const cards = entries.toReversed().map((entry, index) => {
    const picture = entry.picture === undefined
      ? ''
      : `<img src="journal/${escapeHtml(entry.picture.src)}" alt="${escapeHtml(entry.picture.alt)}"${index === 0 ? '' : ' loading="lazy"'} decoding="async">\n`;
    return `<li class="entry sticker${index === 0 ? ' latest' : ''}">
${picture}<div class="text">
<time datetime="${entry.date}">${longDate(entry.date)}</time>
<h3><a href="journal/${entry.slug}.html">${escapeHtml(entry.title)}</a></h3>
<p>${escapeHtml(entry.summary)}</p>
</div>
</li>`;
  });
  return `<section id="journal">
<h2>Build journal</h2>
<ol class="entries" reversed>
${cards.join('\n')}
</ol>
</section>`;
}

function homePage(homeText: string, progress: Progress, entries: Entry[], counts: { label: string; count: number }[]): Page {
  const lines = homeText.split('\n');
  const heading = /^# (.+)$/.exec(lines[0] ?? '')?.[1];
  if (heading === undefined) throw new Error('site/home.md must start with a "# Title" line.');

  const body = lines.slice(1).join('\n');
  const latest = entries.findLast((entry) => entry.picture !== undefined)?.picture;
  return {
    title: `Hey Bible World: ${heading.trim()}`,
    description: plainText(Bun.markdown.html(body.trim().split(/\n{2,}/)[0] ?? '')),
    path: '',
    ...(latest ? { image: `journal/${latest.src}` } : {}),
    main: `<section class="hero">
<h1>${escapeHtml(heading.trim())}</h1>
${markdown(body)}</section>
${progressSection(progress, entries, counts)}
${journalSection(entries)}`,
  };
}

function entryPage(entry: Entry, earlier: Entry | undefined, later: Entry | undefined): Page {
  const link = (other: Entry | undefined, side: string, label: string): string =>
    other === undefined ? '' : `<a class="${side}" href="${other.slug}.html"><small>${label}</small>${escapeHtml(other.title)}</a>`;
  return {
    title: `${entry.title} · Hey Bible World`,
    description: entry.summary,
    path: `journal/${entry.slug}.html`,
    ...(entry.picture ? { image: `journal/${entry.picture.src}` } : {}),
    main: `<article>
<h1>${escapeHtml(entry.title)}</h1>
<div class="body">
${entry.html}</div>
<nav class="around" aria-label="Other entries">${link(earlier, 'earlier', 'Earlier')}${link(later, 'later', 'Later')}</nav>
</article>`,
  };
}

/** Builds the site into `out` and gives the path of every page written, from the site root. */
export async function buildSite({ root, out, siteUrl = SITE_URL }: BuildOptions): Promise<string[]> {
  const address = siteUrl.endsWith('/') ? siteUrl : `${siteUrl}/`;
  const entries = await loadEntries(root);
  const progress = parseProgress(await readFile(join(root, 'site', 'progress.yaml'), 'utf8'), entries.map((entry) => entry.slug));
  const home = await readFile(join(root, 'site', 'home.md'), 'utf8');
  const pages = [
    homePage(home, progress, entries, await countData(root)),
    ...entries.map((entry, index) => entryPage(entry, entries[index - 1], entries[index + 1])),
  ];

  await mkdir(join(out, 'journal'), { recursive: true });
  await mkdir(join(out, 'fonts'), { recursive: true });
  for (const each of pages) await writeFile(join(out, each.path === '' ? 'index.html' : each.path), page(each, address));
  await cp(join(root, 'journal', 'media'), join(out, 'journal', 'media'), { recursive: true });
  await copyFile(join(root, 'site', 'style.css'), join(out, 'style.css'));
  for (const font of FONTS) {
    await copyFile(join(font.folder, 'files', `${font.name}-latin-wght-normal.woff2`), join(out, 'fonts', `${font.name}.woff2`));
    // The SIL Open Font License asks that the license travels with the font.
    await copyFile(join(font.folder, 'LICENSE'), join(out, 'fonts', `${font.name}-LICENSE.txt`));
  }
  return pages.map((each) => (each.path === '' ? 'index.html' : each.path));
}
