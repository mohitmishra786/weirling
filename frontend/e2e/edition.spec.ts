import { expect, test } from "@playwright/test";

// Route the fixture API through Playwright, outside the offline cache.
test.use({ serviceWorkers: "block" });

test("an older edition survives a source-only read, next and return", async ({ page, baseURL }) => {
  const edition = "00000000-0000-4000-8000-000000000010";
  const items = [1, 2].map((n) => {
    const id = `00000000-0000-4000-8000-00000000000${n}`;
    return {
      id, digest_id: edition, content_item_id: id, position: n - 1, section: "lead",
      prs_score: 0.5, signal_breakdown: { edition_minutes: 3 }, saved: false,
      explicit_rating: null, original_only: n === 1,
      content: { id, title: `Story ${n}`, url: "https://example.org/news", kind: "article",
        summary_brief: "One takeaway.", reading_time_minutes: 3, topic_clusters: [] },
    };
  });
  const calls: string[] = [];
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname.split("/api/v1")[1];
    calls.push(path);
    const item = items.find((i) => path === `/content/${i.id}`);
    const responses: Record<string, unknown> = {
      "/auth/session": { authenticated: true, csrf_token: "test" },
      "/auth/me": { onboarding_complete: true, email_verified: true, created_at: "2020-01-01T00:00:00Z" },
      "/metrics/instance-health": { problems: [], owner: false },
      [`/digest/${edition}`]: { id: edition, generated_at: "2026-01-01T00:00:00Z", total_items: 2, items },
      [`/digest/${edition}/prompts`]: [],
      "/digest/emerging": [],
    };
    await route.fulfill({
      headers: {
        "access-control-allow-origin": new URL(baseURL!).origin,
        "access-control-allow-credentials": "true",
        "access-control-allow-headers": "Content-Type, X-CSRF-Token",
        "access-control-allow-methods": "GET, POST, OPTIONS",
      },
      json: item ? { ...item.content, full_text: item.original_only ? null : "Full story" }
        : responses[path] ?? {},
    });
  });
  await page.goto(`/digest?id=${edition}`);
  await expect(page.getByRole("article")).toHaveCount(2);
  expect(calls.filter(path => path.startsWith("/feedback/interaction/"))).toHaveLength(0);
  await page.getByRole("link", {name: "Story 1", exact: true}).click();
  await expect(page.getByText(/Open original at/)).toBeVisible();
  await page.getByRole("link", {name: /Next · 3 min/}).click();
  await expect(page.getByRole("heading", {name: "Story 2"})).toBeVisible();
  await page.getByRole("link", {name: "Back to digest"}).click();
  await expect(page.locator(`#story-${items[1].id}`)).toBeFocused();
  await page.goto(`/read/${items[0].id}`);
  await expect(page.getByText(/Open original at/)).toBeVisible();
  await expect(page.getByRole("navigation", {name: "Digest"})).toHaveCount(0);
  expect(calls).not.toContain("/digest/latest");
});
