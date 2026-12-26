import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { strFromU8, unzipSync } from 'fflate';
import { ifExists } from '../files.js';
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

const ENTITIES: Record<string, string> = { nbsp: ' ', quot: '"', apos: "'", lt: '<', gt: '>', amp: '&' };

/** Removes tags and decodes entities in one pass, so "&amp;quot;" becomes "&quot;", not a quote mark. */
export function stripMarkup(text: string): string {
  return text
    .replace(INLINE_TAGS, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&(?:#(\d+)|#x([0-9a-f]+)|(nbsp|quot|apos|lt|gt|amp));/gi, (m, dec?: string, hex?: string, name?: string) => {
      if (name) return ENTITIES[name.toLowerCase()]!;
      const n = dec ? Number(dec) : parseInt(hex!, 16);
      return n <= 0x10ffff ? String.fromCodePoint(n) : m;
    });
}

/** Every string inside a JSON value, at any depth. */
function jsonStrings(value: unknown): string[] {
  if (typeof value === 'string') return [value];
  if (!value || typeof value !== 'object') return [];
  return Object.values(value).flatMap(jsonStrings);
}

/** The text of a source file, without markup or JSON structure. */
function fileText(name: string, data: Buffer): string {
  if (name.endsWith('.zip')) {
    const entries = unzipSync(new Uint8Array(data), { filter: (f) => /\.(xml|txt)$/i.test(f.name) });
    return Object.values(entries).map((entry) => stripMarkup(strFromU8(entry))).join('\n');
  }
  const text = data.toString('utf8');
  if (name.endsWith('.json')) return stripMarkup(jsonStrings(JSON.parse(text)).join('\n'));
  if (name.endsWith('.jsonl')) {
    const lines = text.split('\n').filter(Boolean);
    return stripMarkup(lines.flatMap((line) => jsonStrings(JSON.parse(line))).join('\n'));
  }
  return text;
}

export interface RecordInfo {
  /** [lat, lon] when the record has coordinates. */
  location?: [number, number];
  /** The record as text for the verifier: its coordinates, then its JSON, cut if long. */
  text: string;
}

const MAX_RECORD_LENGTH = 2000;

/** A long record can be cut off before its coordinates, so they go first. */
function describeRecord(record: unknown, location?: [number, number]): RecordInfo {
  const json = JSON.stringify(record);
  const text = json.length > MAX_RECORD_LENGTH ? `${json.slice(0, MAX_RECORD_LENGTH)}…` : json;
  if (!location) return { text };
  return { location, text: `Coordinates in this record: latitude ${location[0]}, longitude ${location[1]}\n${text}` };
}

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
        const data = await ifExists(readFile(join(this.root, cachePath(source, file))));
        if (!data) throw new Error(`${sourceId}/${file.name} is not downloaded. Run \`bun run sources:fetch\` first.`);
        return { name: file.name, data };
      }),
    );
  }

  private async loadText(sourceId: string): Promise<string> {
    const files = await this.files(sourceId);
    return normalizeText(files.map(({ name, data }) => fileText(name, data)).join('\n'));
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
        const info = describeRecord(r, location);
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
        const lat = coordinate(row.fields.latitude ?? row.fields.openBibleLat);
        const lon = coordinate(row.fields.longitude ?? row.fields.openBibleLong);
        const info = describeRecord(row.fields, lat !== undefined && lon !== undefined ? [lat, lon] : undefined);
        records.set(row.id, info);
        for (const [key, value] of Object.entries(row.fields)) {
          if (key.endsWith('Lookup') && typeof value === 'string') records.set(value, info);
        }
      }
    }
    return records;
  },
};

/** A finite coordinate from a number or numeric string; undefined for missing, empty or non-numeric values. */
function coordinate(value: unknown): number | undefined {
  if (typeof value !== 'number' && (typeof value !== 'string' || value.trim() === '')) return undefined;
  const n = Number(value);
  return Number.isFinite(n) ? n : undefined;
}
