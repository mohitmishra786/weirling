// @vitest-environment jsdom
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ContentKind, Digest, FeedItem } from "../src/lib/types";
import { makeItem } from "./helpers";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
const feed = vi.hoisted(() => vi.fn());
const ok = vi.hoisted(() => () => Promise.resolve(null));
vi.mock("../src/lib/api", () => ({
  api: {
    content: { feed },
    feedback: { getInteraction: ok, interaction: ok, adjustInterests: ok },
    digest: { prompts: () => Promise.resolve([]), emerging: () => Promise.resolve([]), vsNewest: () => Promise.resolve({ available: false, examples: [], interleaving: null }) },
  },
}));

import FeedPage from "../src/app/(app)/feed/page";
import { DigestView } from "../src/components/digest/DigestView";

const content = (title: string, kind: ContentKind) => ({ ...makeItem(), id: title, title, kind });
const row = (title: string, kind: ContentKind): FeedItem =>
  ({ content: content(title, kind), prs_score: 0.5, signal_breakdown: {} }) as FeedItem;

function digest(items: [string, ContentKind][]): Digest {
  return {
    id: "d1", user_id: "u1", generated_at: "2026-12-20T07:00:00Z", delivered_at: null,
    delivery_method: "in_app", section_counts: {}, opened: false, total_items: items.length,
    created_at: "2026-12-20T07:00:00Z",
    items: items.map(([title, kind], position) => ({
      id: title, digest_id: "d1", content_item_id: title, position, section: "lead",
      prs_score: 0.5, signal_breakdown: {}, content: content(title, kind),
    })),
  };
}

describe("digest filter", () => {
  it("shows one kind, with counts, and disables a kind with nothing in it", async () => {
    render(<DigestView digest={digest([["Post", "article"], ["Study", "paper"], ["Study 2", "paper"]])} />);
    expect(screen.getByRole("button", { name: "Videos 0" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Papers 2" }));
    expect(screen.getByText("Study")).toBeInTheDocument();
    expect(screen.queryByText("Post")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "All 3" }));
    expect(screen.getByText("Post")).toBeInTheDocument();
  });

  it("is left out when everything is one kind", () => {
    render(<DigestView digest={digest([["Post", "article"]])} />);
    expect(screen.queryByRole("group", { name: "Show" })).not.toBeInTheDocument();
  });
});

describe("feed filter", () => {
  beforeEach(() => {
    feed.mockReset();
  });

  it("asks the server for one kind and ignores a late answer for the last one", async () => {
    let answerAll: (rows: FeedItem[]) => void = () => {};
    feed.mockImplementation((_page: number, _limit: number, kind?: ContentKind) =>
      kind ? Promise.resolve([row("Study", "paper")]) : new Promise((r) => (answerAll = r)),
    );
    render(<FeedPage />);
    await waitFor(() => expect(feed).toHaveBeenCalledWith(1, 20, undefined));
    await userEvent.click(screen.getByRole("button", { name: "Papers" }));
    expect(await screen.findByText("Study")).toBeInTheDocument();
    expect(feed).toHaveBeenLastCalledWith(1, 20, "paper");
    answerAll([row("Late post", "article")]);
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByText("Late post")).not.toBeInTheDocument();
  });

  it("offers to try again after a failure", async () => {
    feed.mockRejectedValueOnce(new Error("offline")).mockResolvedValue([row("Post", "article")]);
    render(<FeedPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Post")).toBeInTheDocument();
    expect(feed).toHaveBeenLastCalledWith(1, 20, undefined);
  });
});
