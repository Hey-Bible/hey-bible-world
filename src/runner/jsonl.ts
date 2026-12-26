/** Parses JSON Lines. A line that is not complete JSON goes to `onDamaged` (by line number) and is skipped, so one crash does not cost the rest. */
export function parseJsonLines<T>(text: string, onDamaged: (line: number) => void): T[] {
  const values: T[] = [];
  for (const [i, line] of text.split('\n').entries()) {
    if (!line.trim()) continue;
    try {
      values.push(JSON.parse(line) as T);
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
      onDamaged(i + 1);
    }
  }
  return values;
}
