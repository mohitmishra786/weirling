// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Digest } from "../src/lib/types";
import { makeItem } from "./helpers";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));
const ok = vi.hoisted(() => () => Promise.resolve(null));
vi.mock("../src/lib/api", () => ({
  api: {
    feedback: { getInteraction: ok, interaction: ok, adjustInterests: ok },
    digest: { prompts: () => Promise.resolve([]), answerPrompt: ok, dismissPrompt: ok, markOpened: ok, emerging: () => Promise.resolve([]), vsNewest: () => Promise.resolve({ available: false, examples: [], interleaving: null }) },
  },
}));

import { DigestView } from "../src/components/digest/DigestView";

function digest(breakdown: Record<string, string | number>): Digest {
  return {
    id: "d1",
    user_id: "u1",
    generated_at: "2026-10-20T07:00:00Z",
    delivered_at: null,
    delivery_method: "in_app",
    section_counts: { lead: 1 },
    opened: false,
    total_items: 1,
    created_at: "2026-10-20T07:00:00Z",
    items: [
      {
        id: "di1",
        digest_id: "d1",
        content_item_id: "item-1",
        position: 0,
        section: "lead",
        prs_score: 0.7,
        signal_breakdown: breakdown,
        content: makeItem(),
      },
    ],
  };
}

describe("DigestView", () => {
  it("explains a quiet-day catch-up edition (#142)", () => {
    render(<DigestView digest={digest({ fallback_reason: "Your sources were quiet: catching up from the last two weeks" })} />);
    expect(screen.getByText(/Your sources were quiet today/)).toBeInTheDocument();
  });

  it("does not call the day quiet because one older unread item was picked", () => {
    render(<DigestView digest={digest({ fallback_reason: "Unread from the last two weeks" })} />);
    expect(screen.queryByText(/Your sources were quiet today/)).not.toBeInTheDocument();
  });

  it("uses the estimate recorded at selection even after a summary changes it", () => {
    render(<DigestView digest={digest({ edition_minutes: 4 })} />);
    expect(screen.getByText(/About 4 min to read/)).toBeInTheDocument();
  });

  it("offers a way out when nothing fits", () => {
    render(<DigestView digest={{ ...digest({}), total_items: 0, items: [] }} />);
    expect(screen.getByRole("link", { name: "Browse your feed" })).toHaveAttribute("href", "/feed");
  });

  it("shows the item count and no banner on a normal day", () => {
    render(<DigestView digest={digest({ semantic: 0.5 })} />);
    expect(screen.getByText(/1 item · About 6 min to read/)).toBeInTheDocument();
    expect(screen.queryByText(/Your sources were quiet today/)).not.toBeInTheDocument();
  });
});
