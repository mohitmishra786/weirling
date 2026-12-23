import { describe, expect, it } from "vitest";
import { articleToHtml, isVideo } from "../src/lib/article";
import { summaryParts } from "../src/lib/summary";

describe("articleToHtml", () => {
  it("cleans a video description", () => {
    const html = articleToHtml(
      "https://cppcon.org\u200b\n---\n\nBack to Basics - CppCon 2026\n---\n\nBugs cost less early.\n\nWe cover:\n- Warnings\n- Sanitizers\n\nSlides: https://github.com/CppCon/CppCon2026/blob/main/Presentations/a-very-long-name.pdf.",
      "Back to Basics - CppCon 2026",
    );
    expect(html).toBe(
      "<p>Bugs cost less early.</p><p>We cover:</p><ul><li>Warnings</li><li>Sanitizers</li></ul>" +
        '<p>Slides: <a href="https://github.com/CppCon/CppCon2026/blob/main/Presentations/a-very-long-name.pdf">github.com/CppCon/CppCon2026/blob/main/Pr…</a>.</p>',
    );
  });

  it("keeps feed HTML as it is and escapes text that only looks like a tag", () => {
    expect(articleToHtml("<p>Hi</p>", "t")).toBe("<p>Hi</p>");
    expect(articleToHtml("Use Vec<String> & friends", "t")).toBe("<p>Use Vec&lt;String&gt; &amp; friends</p>");
  });

  it("keeps a body that is only a link", () => {
    expect(articleToHtml("https://example.com/a", "t")).toContain('href="https://example.com/a"');
  });
});

describe("isVideo", () => {
  it("knows video hosts", () => {
    expect(isVideo("https://m.youtube.com/watch?v=1")).toBe(true);
    expect(isVideo("https://notyoutube.com/a")).toBe(false);
    expect(isVideo("not a url")).toBe(false);
  });
});

describe("summaryParts", () => {
  it("splits the opening from the points", () => {
    expect(summaryParts("Opening.\n\n- One\n- Two")).toEqual({ lead: "Opening.", points: ["One", "Two"] });
    expect(summaryParts("Old single paragraph.")).toEqual({ lead: "Old single paragraph.", points: [] });
    expect(summaryParts(null)).toEqual({ lead: "", points: [] });
  });
});
