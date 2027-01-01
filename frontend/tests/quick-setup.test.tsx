// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { it, expect, vi } from "vitest";
import { SampleEdition } from "../src/components/marketing/SampleEdition";
import { QuickSetup } from "../src/components/onboarding/QuickSetup";

const add = vi.hoisted(() => vi.fn().mockResolvedValue({}));
const update = vi.hoisted(() => vi.fn().mockResolvedValue({}));
vi.mock("../src/lib/api", () => ({api: {
  sources: {list: async () => [], add, starterPacks: async () => []},
  onboarding: {complete: async () => ({}), startFirstDigest: async () => ({})},
  preferences: {update},
}}));

it("keeps the sample local and changes the story set with the budget", async () => {
  render(<SampleEdition />);
  expect(screen.getAllByRole("article")).toHaveLength(3);
  await userEvent.click(screen.getByText("5 min"));
  expect(screen.getAllByRole("article")).toHaveLength(1);
  await userEvent.click(screen.getByText("20 min"));
  expect(screen.getAllByRole("article")).toHaveLength(4);
  expect(add).not.toHaveBeenCalled();
});
it("adds a feed before the budget step and retries without subscribing twice", async () => {
  const done = vi.fn();
  render(<QuickSetup onDone={done} />);
  await userEvent.type(screen.getByLabelText("Feed or website URL"), "https://example.org");
  await userEvent.click(screen.getByText("Continue"));
  expect(add).toHaveBeenCalledOnce();
  await userEvent.click(screen.getByText("5 min"));
  update.mockRejectedValueOnce(new Error("offline"));
  await userEvent.click(screen.getByText("Build my edition"));
  expect(await screen.findByRole("alert")).toHaveTextContent("offline");
  await userEvent.click(screen.getByText("Build my edition"));
  expect(update).toHaveBeenLastCalledWith(expect.objectContaining({digest_minutes:5, digest_frequency:"in_app_only"}));
  expect(add).toHaveBeenCalledOnce();
  expect(done).toHaveBeenCalledOnce();
});
