// Stored summaries are plain text: an opening, then optional "- " lines.
export interface SummaryParts {
  lead: string;
  points: string[];
}

const POINT = /^\s*[-*•]\s+/;

export function summaryParts(text: string | null | undefined): SummaryParts {
  const lead: string[] = [];
  const points: string[] = [];
  for (const line of (text ?? "").split("\n")) {
    if (!line.trim()) continue;
    if (POINT.test(line)) points.push(line.replace(POINT, "").trim());
    else lead.push(line.trim());
  }
  return { lead: lead.join(" "), points };
}
