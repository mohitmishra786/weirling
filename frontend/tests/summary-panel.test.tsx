// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { SummaryPanel } from "../src/components/reader/SummaryPanel";
import { makeItem } from "./helpers";

const item = makeItem({ summary_detailed: "The opening.\n\n- First point" });

describe("SummaryPanel", () => {
  beforeEach(() => window.localStorage.clear());

  it("starts open, closes on a tap, and stays closed for the next article", async () => {
    const { unmount } = render(<SummaryPanel item={item} />);
    const heading = screen.getByRole("button", { name: "AI summary" });
    expect(heading).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("First point")).toBeVisible();
    await userEvent.click(heading);
    expect(heading).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("First point")).not.toBeVisible();
    unmount();

    render(<SummaryPanel item={item} />);
    expect(await screen.findByRole("button", { expanded: false })).toBeInTheDocument();
  });

  it("is absent when there is no summary", () => {
    const { container } = render(<SummaryPanel item={makeItem({ summary_brief: null, summary_detailed: null })} />);
    expect(container).toBeEmptyDOMElement();
  });
});
