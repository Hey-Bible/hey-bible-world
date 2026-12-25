import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { strFromU8, unzipSync } from 'fflate';
import { cachePath, type Registry, type Source } from '../sources/registry.js';

/** Makes quotes comparable across line wrapping and typographic variants. */
export function normalizeText(text: string): string {
  return text
    .normalize('NFC')
    .replace(/[‘’‛′]/g, "'")
    .replace(/[“”‟″]/g, '"')
    .replace(/[‐-―]/g, '-')
    .replace(/\s+/g, ' ')
    .replace(/([([]) /g, '$1')
    .replace(/ ([)\],.;:!?])/g, '$1')
    .trim();
}

const INLINE_TAGS = /<\/?(?:i|b|em|strong|span|a|sup|sub|small|u)(?:\s[^>]*)?>/gi;

function stripMarkup(text: string): string {
  return text.replace(INLINE_TAGS, '').replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'");
}

function jsonStrings(value: unknown, out: string[]): void {
  if (typeof value === 'string') out.push(value);
  else if (Array.isArray(value)) for (const v of value) jsonStrings(v, out);
  else if (value && typeof value === 'object') for (const v of Object.values(value)) jsonStrings(v, out);
}

export interface RecordInfo {
  /** [lat, lon] when the record has coordinates. */
  location?: [number, number];
  /** The record itself as JSON, shortened, for showing to a reviewer or the verifier. */
  raw?: string;
}

const shorten = (value: unknown, max = 2000): string => {
  const text = JSON.stringify(value);
  return text.length > max ? `${text.slice(0, max)}…` : text;
};

/** A long record can be cut off before its coordinates, so they go first. */
const describeRecord = (record: unknown, location?: [number, number]): string =>
  `${location ? `Coordinates in this record: latitude ${location[0]}, longitude ${location[1]}\n` : ''}${shorten(record)}`;

/** Searchable text and records for the imported sources, loaded on first use. */
export class SourceTexts {
  private texts = new Map<string, Promise<string>>();
  private records = new Map<string, Promise<Map<string, RecordInfo>>>();

  constructor(
    private readonly root: string,
    private readonly registry: Registry,
  ) {}

  source(id: string): Source | undefined {
    return this.registry.sources.find((s) => s.id === id);
  }

  private text(sourceId: string): Promise<string> {
    let text = this.texts.get(sourceId);
    if (!text) {
      text = this.loadText(sourceId);
      this.texts.set(sourceId, text);
    }
    return text;
  }

  /** Whether the normalized quote appears in the source's stored text. */
  async contains(sourceId: string, quote: string): Promise<boolean> {
    return (await this.text(sourceId)).includes(normalizeText(quote));
  }

  /** The quote with up to `radius` characters of surrounding text on each side, or undefined if absent. */
  async excerpt(sourceId: string, quote: string, radius = 600): Promise<string | undefined> {
    const text = await this.text(sourceId);
    const needle = normalizeText(quote);
    const at = text.indexOf(needle);
    if (at < 0) return undefined;
    const start = Math.max(0, at - radius);
    const end = Math.min(text.length, at + needle.length + radius);
    return `${start > 0 ? '…' : ''}${text.slice(start, end)}${end < text.length ? '…' : ''}`;
  }

  /** Looks up a record id in a structured dataset. Returns undefined if the dataset has no such record. */
  async record(sourceId: string, id: string): Promise<RecordInfo | undefined> {
    let records = this.records.get(sourceId);
    if (!records) {
      records = this.loadRecords(sourceId);
      this.records.set(sourceId, records);
    }
    return (await records).get(id);
  }

  supportsRecords(sourceId: string): boolean {
    return sourceId in RECORD_LOADERS;
  }

  private async files(sourceId: string): Promise<{ name: string; data: Buffer }[]> {
    const source = this.source(sourceId);
    if (!source?.files) return [];
    return Promise.all(
      source.files.map(async (file) => {
        try {
          return { name: file.name, data: await readFile(join(this.root, cachePath(source, file))) };
        } catch {
          throw new Error(`${sourceId}/${file.name} is not downloaded. Run \`npm run sources:fetch\` first.`);
        }
      }),
    );
  }

  private async loadText(sourceId: string): Promise<string> {
    const parts: string[] = [];
    for (const { name, data } of await this.files(sourceId)) {
      if (name.endsWith('.zip')) {
        const entries = unzipSync(new Uint8Array(data), { filter: (f) => /\.(xml|txt)$/i.test(f.name) });
        for (const entry of Object.values(entries)) parts.push(stripMarkup(strFromU8(entry)));
      } else if (name.endsWith('.json') || name.endsWith('.jsonl')) {
        const text = data.toString('utf8');
        const values = name.endsWith('.jsonl') ? text.split('\n').filter(Boolean).map((l) => JSON.parse(l) as unknown) : [JSON.parse(text) as unknown];
        const strings: string[] = [];
        for (const v of values) jsonStrings(v, strings);
        parts.push(stripMarkup(strings.join('\n')));
      } else {
        parts.push(data.toString('utf8'));
      }
    }
    return normalizeText(parts.join('\n'));
  }

  private async loadRecords(sourceId: string): Promise<Map<string, RecordInfo>> {
    const loader = RECORD_LOADERS[sourceId];
    if (!loader) return new Map();
    return loader(await this.files(sourceId));
  }
}

type RecordLoader = (files: { name: string; data: Buffer }[]) => Map<string, RecordInfo>;

const parseLonLat = (value: unknown): [number, number] | undefined => {
  if (typeof value !== 'string') return undefined;
  const [lon, lat] = value.split(',').map(Number);
  return lon !== undefined && lat !== undefined && Number.isFinite(lat) && Number.isFinite(lon) ? [lat, lon] : undefined;
};

/** How records are identified in each structured dataset we cite by record id. */
const RECORD_LOADERS: Record<string, RecordLoader> = {
  // OpenBible.info: ancient places by friendly_id ("Bethlehem 1") or id ("a112427"), located by
  // their top-ranked identification; modern places by id or friendly_id.
  'openbible-geocoding': (files) => {
    const records = new Map<string, RecordInfo>();
    for (const { name, data } of files) {
      if (!name.endsWith('.jsonl') || name === 'source.jsonl') continue;
      for (const line of data.toString('utf8').split('\n')) {
        if (!line) continue;
        const r = JSON.parse(line) as {
          id: string;
          friendly_id?: string;
          lonlat?: string;
          identifications?: { resolutions?: { lonlat?: string }[] }[];
        };
        const location = parseLonLat(r.lonlat ?? r.identifications?.[0]?.resolutions?.[0]?.lonlat);
        const info: RecordInfo = { raw: describeRecord(r, location), ...(location ? { location } : {}) };
        records.set(r.id, info);
        if (r.friendly_id && !records.has(r.friendly_id)) records.set(r.friendly_id, info);
      }
    }
    return records;
  },
  // Theographic: records by Airtable id or by their *Lookup field ("bethlehem_1").
  theographic: (files) => {
    const records = new Map<string, RecordInfo>();
    for (const { name, data } of files) {
      if (name === 'easton.json') continue;
      const rows = JSON.parse(data.toString('utf8')) as { id: string; fields: Record<string, unknown> }[];
      for (const row of rows) {
        const lat = Number(row.fields.latitude ?? row.fields.openBibleLat);
        const lon = Number(row.fields.longitude ?? row.fields.openBibleLong);
        const location: [number, number] | undefined =
          Number.isFinite(lat) && Number.isFinite(lon) && row.fields.latitude !== undefined ? [lat, lon] : undefined;
        const info: RecordInfo = { raw: describeRecord(row.fields, location), ...(location ? { location } : {}) };
        records.set(row.id, info);
        for (const [key, value] of Object.entries(row.fields)) {
          if (key.endsWith('Lookup') && typeof value === 'string') records.set(value, info);
        }
      }
    }
    return records;
  },
};
