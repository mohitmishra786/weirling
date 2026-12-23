import { describe, expect, it } from "vitest";
import { PageSpeed, median, pageRoute } from "../src/lib/pageSpeed";

describe("page speed", () => {
  it("never sends which article was open", () => {
    expect(pageRoute("/read/8b1f")).toBe("/read");
    expect(pageRoute("/digest")).toBe("/digest");
    expect(pageRoute("/")).toBe("/");
  });

  it("keeps the last value of each known metric and sends it once", () => {
    const speed = new PageSpeed();
    speed.record("LCP", 900);
    speed.record("LCP", 1200);
    speed.record("Next.js-hydration", 40);
    expect(speed.take([300, 100, 200])).toEqual([
      { metric: "LCP", value: 1200 },
      { metric: "API", value: 200 },
    ]);
    expect(speed.take()).toEqual([]);
  });

  it("takes the middle of an even number of calls", () => {
    expect(median([1, 3])).toBe(2);
    expect(median([])).toBeNull();
  });
});
