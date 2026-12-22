// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { preferences } = vi.hoisted(() => ({
  preferences: { get: vi.fn(), update: vi.fn(), interestGraph: vi.fn() },
}));
vi.mock("../src/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../src/lib/api")>();
  return { ...actual, api: { ...actual.api, preferences: { ...actual.api.preferences, ...preferences } } };
});
vi.mock("../src/components/NewsletterAddressCard", () => ({ NewsletterAddressCard: () => null }));
vi.mock("../src/components/PushAlerts", () => ({ PushAlerts: () => null }));
vi.mock("../src/components/PlanSection", () => ({ PlanSection: () => null }));
vi.mock("../src/components/LlmKeySection", () => ({ LlmKeySection: () => null }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import PreferencesPage from "../src/app/(app)/preferences/page";

const server = {
  digest_frequency: "daily",
  digest_time_morning: "07:00:00",
  digest_max_items: 12,
  digest_minutes: null,
  serendipity_percentage: 15,
  timezone: "UTC",
  preferred_languages: [],
  weekly_email: false,
  collaborative_opt_out: false,
};

describe("Preferences drafts", () => {
  beforeEach(() => {
    cleanup();
    vi.clearAllMocks();
    preferences.get.mockResolvedValue(server);
    preferences.interestGraph.mockResolvedValue({ nodes: [], edges: [] });
    preferences.update.mockImplementation(async (body: object) => ({ ...server, ...body }));
  });

  it.each([/Email me once a week/, /Count my reading/])("keeps an unsaved reading budget when %s is toggled", async (label) => {
    render(<PreferencesPage />);
    const budget = await screen.findByLabelText("Reading time per digest");
    fireEvent.change(budget, { target: { value: "10" } });
    const box = screen.getByRole("checkbox", { name: label }) as HTMLInputElement;
    const before = box.checked;
    fireEvent.click(box);
    await waitFor(() => expect(box.checked).toBe(!before));
    expect(budget).toHaveValue("10");

    fireEvent.click(screen.getByRole("button", { name: /save preferences/i }));
    await waitFor(() => expect(preferences.update).toHaveBeenLastCalledWith(expect.objectContaining({ digest_minutes: 10 })));
  });
});
