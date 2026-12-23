// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  creators: {
    following: vi.fn(),
    capabilities: vi.fn(() =>
      Promise.resolve({
        blog: { tracking_tier: "fully_tracked", display_label: "Blog / Site" },
        linkedin: { tracking_tier: "unsupported", display_label: "LinkedIn" },
      }),
    ),
    add: vi.fn(() => Promise.resolve({ creator: {}, platforms_discovered: 1, warning: null })),
    delete: vi.fn(() => Promise.resolve()),
  },
}));
vi.mock("../src/lib/api", () => ({ api }));

import CreatorsPage from "../src/app/(app)/creators/page";

const matt = {
  name: "Matt Godbolt",
  creator_id: null,
  platforms: [{ platform: "youtube", display_label: "YouTube", url: "https://youtube.com/c/1", source_id: "s1" }],
  latest: [{ id: "p1", title: "Advent day 23", published_at: "2026-12-23T08:00:00Z" }],
  last_published_at: "2026-12-23T08:00:00Z",
};

describe("Creators page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("lists the people behind the sources with their posts", async () => {
    api.creators.following.mockResolvedValue([matt]);
    render(<CreatorsPage />);
    expect(await screen.findByRole("heading", { name: "Matt Godbolt" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Advent day 23/ })).toHaveAttribute("href", "/read/p1");
    // Found in a source: nothing to remove here.
    expect(screen.queryByRole("button", { name: "Remove" })).not.toBeInTheDocument();
    expect(await screen.findByText("Works with Blog / Site.")).toBeInTheDocument();
    expect(screen.getByText(/LinkedIn don't let readers follow posts/)).toBeInTheDocument();
  });

  it("says how to get creators when there are none", async () => {
    api.creators.following.mockResolvedValue([]);
    render(<CreatorsPage />);
    expect(await screen.findByRole("heading", { name: "No creators yet" })).toBeInTheDocument();
  });

  it("offers a retry when loading fails, and reloads after adding", async () => {
    api.creators.following.mockRejectedValueOnce(new Error("down")).mockResolvedValue([matt]);
    render(<CreatorsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Matt Godbolt" })).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Add a creator"), "https://xania.org");
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(api.creators.add).toHaveBeenCalledWith("https://xania.org");
    expect(api.creators.following).toHaveBeenCalledTimes(3);
  });
});
