// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ feedback: { adjustInterests: vi.fn(() => Promise.resolve({})), interaction: vi.fn(() => Promise.resolve({})) } }));
vi.mock("../src/lib/api", () => ({ api }));

import { GotItToast } from "../src/components/reader/GotItToast";

describe("GotItToast", () => {
  it("offers more of the topic after a full read", async () => {
    render(<GotItToast contentItemId="i1" topic="compilers" activeTimeMs={240_000} onClose={() => {}} />);
    expect(screen.getByText(/You finished this in 4 min/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "More" }));
    expect(api.feedback.adjustInterests).toHaveBeenCalledWith("compilers", "boost");
    expect(screen.getByText("Got it: more compilers.")).toBeInTheDocument();
  });

  it("Less suppresses the topic", async () => {
    render(<GotItToast contentItemId="i1" topic="crypto" activeTimeMs={60_000} onClose={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Less" }));
    expect(api.feedback.adjustInterests).toHaveBeenCalledWith("crypto", "suppress");
  });

  it("rates the article when it has no named topic", async () => {
    api.feedback.adjustInterests.mockClear();
    render(<GotItToast contentItemId="i1" activeTimeMs={60_000} onClose={() => {}} />);
    expect(screen.getByText(/More like this\?/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "More" }));
    expect(api.feedback.interaction).toHaveBeenCalledWith({ content_item_id: "i1", explicit_rating: 1 });
    expect(api.feedback.adjustInterests).not.toHaveBeenCalled();
  });

  it("can be dismissed without adjusting anything", async () => {
    api.feedback.adjustInterests.mockClear();
    const onClose = vi.fn();
    render(<GotItToast contentItemId="i1" topic="x" activeTimeMs={1000} onClose={onClose} />);
    await userEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(onClose).toHaveBeenCalled();
    expect(api.feedback.adjustInterests).not.toHaveBeenCalled();
  });
});
