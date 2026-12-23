// @vitest-environment jsdom
import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const report = vi.hoisted(() => ({ record: (_: { name: string; value: number }) => {} }));
vi.mock("next/web-vitals", () => ({
  useReportWebVitals: (record: typeof report.record) => {
    report.record = record;
  },
}));

import { PageSpeedReporter } from "../src/components/PageSpeedReporter";

describe("PageSpeedReporter", () => {
  afterEach(() => vi.restoreAllMocks());

  it("sends during the hide event, and API time once it has some", () => {
    const sent: { measurements: { metric: string }[] }[] = [];
    Object.assign(navigator, { sendBeacon: (_url: string, body: string) => sent.push(JSON.parse(body)) });
    window.matchMedia = vi.fn().mockReturnValue({ matches: true });
    const entries = vi.spyOn(performance, "getEntriesByType").mockReturnValue([]);
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    const hide = () => document.dispatchEvent(new Event("visibilitychange", { bubbles: true }));

    render(<PageSpeedReporter />);
    // The browser's own listeners report last values while the event runs.
    document.addEventListener("visibilitychange", () => report.record({ name: "CLS", value: 0.01 }), { once: true });
    hide();
    expect(sent).toHaveLength(1);
    expect(sent[0]).toMatchObject({ route: "/", device: "phone", measurements: [{ metric: "CLS", value: 0.01 }] });

    entries.mockReturnValue([{ name: "http://localhost:8000/api/v1/digest/latest", duration: 250 }] as never);
    hide();
    expect(sent[1].measurements).toEqual([{ metric: "API", value: 250 }]);
    hide();
    expect(sent).toHaveLength(2);
  });
});
