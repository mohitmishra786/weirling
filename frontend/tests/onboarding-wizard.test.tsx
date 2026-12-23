// @vitest-environment jsdom
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace }) }));
const api = vi.hoisted(() => ({
  onboarding: {
    expandInterests: vi.fn(() => Promise.resolve({ topics: ["Rust", "PostgreSQL"], suggestions: ["Compilers"] })),
    complete: vi.fn(() => Promise.resolve({ status: "ok" })),
    startFirstDigest: vi.fn(() => Promise.resolve({})),
    calibration: vi.fn(() => Promise.resolve([])),
    rateCalibration: vi.fn(),
  },
  sources: {
    starterPacks: vi.fn(() =>
      Promise.resolve([
        { id: "systems-programming", title: "Systems Programming", feed_count: 12, feeds: [], suggested: true, subscribed: 0 },
      ]),
    ),
    subscribePacks: vi.fn(() => Promise.resolve({ status: "ok", packs: ["systems-programming"], subscribed: 12 })),
    importFeeds: vi.fn(),
    importSaved: vi.fn(),
    importJob: vi.fn(),
    add: vi.fn(() => Promise.resolve({})),
  },
  newsletter: {
    address: vi.fn(() => Promise.resolve({ address: "u.abc@in.example.com", inbound_configured: false, email_verified: true })),
  },
  creators: { add: vi.fn() },
  preferences: { update: vi.fn(() => Promise.resolve({})) },
}));
vi.mock("../src/lib/api", () => ({ api }));

import { OnboardingWizard } from "../src/components/onboarding/OnboardingWizard";

async function next() {
  await userEvent.click(screen.getByRole("button", { name: /Continue|Skip for now/ }));
}

describe("OnboardingWizard", () => {
  it("expands interests into editable topic chips", async () => {
    render(<OnboardingWizard />);
    await userEvent.type(screen.getByRole("textbox"), "rust, postgres internals");
    await next();
    expect(await screen.findByText("Rust")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove topic Rust" }));
    expect(screen.queryByText("Rust")).not.toBeInTheDocument();
  });

  it("adds several topics at once from commas, a paste, or a suggestion", async () => {
    render(<OnboardingWizard />);
    await userEvent.type(screen.getByRole("textbox"), "rust");
    await next();
    const input = await screen.findByLabelText("Add topics");
    await userEvent.type(input, "Robotics, rust, JE");
    expect(screen.getByRole("button", { name: "Remove topic Robotics" })).toBeInTheDocument();
    expect(input).toHaveValue("JE");
    await userEvent.type(input, "PA{Enter}");
    await userEvent.click(input);
    await userEvent.paste("Linkers, ELF; GPUs\n- Consensus algorithms");
    for (const topic of ["JEPA", "Linkers", "ELF", "GPUs", "Consensus algorithms"]) {
      expect(screen.getByRole("button", { name: `Remove topic ${topic}` })).toBeInTheDocument();
    }
    expect(screen.getAllByRole("button", { name: /^Remove topic rust$/i })).toHaveLength(1);

    expect(screen.queryByRole("button", { name: "Remove topic Compilers" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Add topic Compilers" }));
    expect(screen.getByRole("button", { name: "Remove topic Compilers" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add topic Compilers" })).not.toBeInTheDocument();
  });

  it("asks for interests before continuing", async () => {
    render(<OnboardingWizard />);
    await next();
    expect(screen.getByText(/Tell us a little about what you read/)).toBeInTheDocument();
  });

  it("subscribes the selected starter packs when moving on (#152)", async () => {
    render(<OnboardingWizard />);
    await userEvent.type(screen.getByRole("textbox"), "rust");
    await next(); // -> Confirm Topics
    await screen.findByText("Rust");
    await next(); // -> Starter Packs
    expect(await screen.findByRole("button", { name: /Systems Programming/ })).toHaveAttribute("aria-pressed", "true");
    await next();
    expect(api.sources.subscribePacks).toHaveBeenCalledWith(["systems-programming"]);
    expect(await screen.findByText(/Coming from another reader/)).toBeInTheDocument();
  });

  it("walks through every step and saves the chosen time and email setting (#201)", async () => {
    render(<OnboardingWizard />);
    await userEvent.type(screen.getByRole("textbox"), "rust");
    await next(); // Confirm Topics
    await screen.findByText("Rust");
    for (const heading of ["Starter Packs", "Add Sources", "Newsletters", "Add Creators", "Rate Headlines", "Digest Preferences"]) {
      await next();
      expect(await screen.findByText(new RegExp(`: ${heading}$`))).toBeInTheDocument();
    }
    const time = screen.getByLabelText("Delivery time");
    await userEvent.clear(time);
    await userEvent.type(time, "06:30");
    await userEvent.click(screen.getByLabelText(/Email me the digest/));
    await userEvent.click(screen.getByRole("button", { name: "Start Weirling" }));

    expect(api.onboarding.complete).toHaveBeenCalledWith(
      expect.objectContaining({ confirmed_topics: ["Rust", "PostgreSQL"], sample_ratings: [] }),
    );
    expect(api.preferences.update).toHaveBeenCalledWith(
      expect.objectContaining({ digest_frequency: "in_app_only", digest_time_morning: "06:30:00" }),
    );
    expect(replace).toHaveBeenCalledWith("/digest");
  });

  it("keeps the selected packs and stays put when subscribing fails", async () => {
    api.sources.subscribePacks.mockRejectedValueOnce(new Error("Service unavailable"));
    render(<OnboardingWizard />);
    await userEvent.type(screen.getByRole("textbox"), "rust");
    await next(); // Confirm Topics
    await screen.findByText("Rust");
    await next(); // Starter Packs
    const pack = await screen.findByRole("button", { name: /Systems Programming/ });
    await next(); // tries to subscribe, fails
    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't follow those packs");
    expect(screen.getByText(/: Starter Packs$/)).toBeInTheDocument();
    expect(pack).toHaveAttribute("aria-pressed", "true");
  });

  async function walkToEnd() {
    await userEvent.type(screen.getByRole("textbox"), "rust");
    await next(); // Confirm Topics
    await screen.findByText("Rust");
    for (let i = 0; i < 6; i++) await next();
    await screen.findByText(/: Digest Preferences$/);
  }

  it("hands back to the page that hosts it instead of navigating to itself", async () => {
    replace.mockClear();
    const onDone = vi.fn();
    render(<OnboardingWizard onDone={onDone} />);
    await walkToEnd();
    await userEvent.click(screen.getByRole("button", { name: "Start Weirling" }));
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
    expect(replace).not.toHaveBeenCalled();
  });

  it("finishes when onboarding was already saved by an earlier click", async () => {
    api.onboarding.complete.mockRejectedValueOnce(new Error("Onboarding already completed"));
    const onDone = vi.fn();
    render(<OnboardingWizard onDone={onDone} />);
    await walkToEnd();
    await userEvent.click(screen.getByRole("button", { name: "Start Weirling" }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(api.preferences.update).toHaveBeenCalled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
