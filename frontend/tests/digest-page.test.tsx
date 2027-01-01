// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import DigestPage from "../src/app/(app)/digest/page";
import { api, ApiError } from "../src/lib/api";

vi.mock("../src/lib/api", () => ({
  ApiError: class extends Error {
    constructor(public status: number, message: string) { super(message); }
  },
  api: {
    auth: { me: async () => ({ onboarding_complete: true, created_at: "2020-01-01" }) },
    digest: { latest: vi.fn(), generate: vi.fn() },
  },
}));

it("shows one retry alert on failed generation and restores the empty state on retry", async () => {
  vi.mocked(api.digest.latest).mockRejectedValue(new ApiError(404, "No edition"));
  vi.mocked(api.digest.generate).mockRejectedValueOnce(new Error("Generation failed"));
  const user = userEvent.setup();
  render(<DigestPage />);
  const generate = await screen.findByRole("button", { name: "Generate digest" });
  await user.click(generate);
  expect(await screen.findByRole("alert")).toHaveTextContent("Generation failed");
  expect(screen.queryByText("No digest yet")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByRole("button", { name: "Generate digest" })).toBeEnabled();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(api.digest.generate).toHaveBeenCalledOnce();
});
