import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const PLACEHOLDER = /\{\{\s*([a-zA-Z][a-zA-Z0-9_]*)\s*\}\}/g;

/** Fills `{{name}}` placeholders. Every placeholder must have a value, so a typo fails loudly instead of reaching the agent. */
export function renderPrompt(template: string, vars: Record<string, string>): string {
  const missing = new Set<string>();
  const text = template.replace(PLACEHOLDER, (_, name: string) => {
    const value = vars[name];
    if (value === undefined) {
      missing.add(name);
      return '';
    }
    return value;
  });
  if (missing.size > 0) throw new Error(`Prompt has no value for: ${[...missing].join(', ')}`);
  return text;
}

export async function loadPromptTemplate(promptsDir: string, jobType: string): Promise<string> {
  return readFile(join(promptsDir, `${jobType}.md`), 'utf8');
}
