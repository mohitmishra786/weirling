// Page timings from this browser, sent to this instance's own server when the
// page is hidden. No account, address or article is included.

export interface Measurement {
  metric: string;
  value: number;
}

const REPORTED = new Set(["TTFB", "FCP", "LCP", "INP", "CLS"]);

/** "/read/123" and "/read/456" are one page: only the first part is sent. */
export function pageRoute(pathname: string): string {
  return `/${pathname.split("/")[1] ?? ""}`;
}

export function median(values: number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

/** The latest value of each metric; the browser revises LCP, INP and CLS. */
export class PageSpeed {
  private values = new Map<string, number>();

  record(metric: string, value: number): void {
    if (REPORTED.has(metric)) this.values.set(metric, value);
  }

  /** What to send, once: later calls return only what was recorded since. */
  take(apiDurations: number[] = []): Measurement[] {
    const out = [...this.values].map(([metric, value]) => ({ metric, value }));
    this.values.clear();
    const api = median(apiDurations);
    if (api !== null) out.push({ metric: "API", value: api });
    return out;
  }
}
