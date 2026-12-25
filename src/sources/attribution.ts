import type { Registry } from './registry.js';

export const ATTRIBUTION_PATH = 'ATTRIBUTION.md';

const LICENSE_NAMES: Record<string, string> = {
  'CC0-1.0': 'CC0 1.0',
  'CC-BY-4.0': 'CC BY 4.0',
  'CC-BY-SA-4.0': 'CC BY-SA 4.0',
  'public-domain': 'Public domain',
};

/** Builds ATTRIBUTION.md from the registry. The output depends only on the registry. */
export function renderAttribution(registry: Registry): string {
  const imported = registry.sources.filter((s) => s.status === 'imported').sort((a, b) => a.id.localeCompare(b.id));
  const lines = [
    '# Attribution',
    '',
    '<!-- Generated from sources/registry.yaml by `npm run sources:attribution`. Do not edit by hand. -->',
    '',
    'Hey Bible World builds on the following sources. We thank everyone who made them freely available.',
    '',
  ];
  for (const source of imported) {
    lines.push(`## ${source.title}`, '');
    lines.push(`${source.attribution}`, '');
    lines.push(`- Publisher: ${source.publisher}`);
    lines.push(`- Source: <${source.url}>`);
    lines.push(`- License: ${LICENSE_NAMES[source.license] ?? source.license}`);
    lines.push(`- Used for: ${source.used_for}`);
    if (source.notes) lines.push(`- Notes: ${source.notes}`);
    lines.push('');
  }
  return `${lines.join('\n').trimEnd()}\n`;
}
