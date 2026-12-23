/** Topics in a typed or pasted list: commas, semicolons and line breaks separate them. */
export function splitTopics(text: string): string[] {
  return text
    .split(/[,;\n]+/)
    .map((t) => t.replace(/^\s*(?:[-*\u2022]|\d+[.)])\s+/, "").replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

/** `current` plus the new topics it doesn't have yet, ignoring case. */
export function mergeTopics(current: string[], added: string[]): string[] {
  const seen = new Set(current.map((t) => t.toLowerCase()));
  const fresh = added.filter((t) => !seen.has(t.toLowerCase()) && seen.add(t.toLowerCase()));
  return [...current, ...fresh];
}
