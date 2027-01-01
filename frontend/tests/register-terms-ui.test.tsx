// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import RegisterPage from "../src/app/(auth)/register/page";

const registrationMock = vi.hoisted(() => vi.fn());
const registerMock = vi.hoisted(() => vi.fn());
vi.mock("../src/lib/api", () => ({
  api: {
    auth: {
      registration: registrationMock,
      register: registerMock,
    },
  },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
}));

describe("Registration terms consent checkbox (#181)", () => {
  it("renders required consent checkbox only when hosted is true", async () => {
    registrationMock.mockResolvedValueOnce({
      mode: "open",
      open: true,
      invite_required: false,
      first_account: false,
      hosted: true,
    });
    render(<RegisterPage />);

    const checkbox = await screen.findByRole("checkbox", {
      name: /I agree to the Terms and the Privacy policy/i,
    });
    expect(checkbox).toBeInTheDocument();
    expect(checkbox).toBeRequired();

    const termsLink = screen.getByRole("link", { name: "Terms" });
    expect(termsLink).toHaveAttribute("href", "/terms");
    const privacyLink = screen.getByRole("link", { name: "Privacy policy" });
    expect(privacyLink).toHaveAttribute("href", "/privacy");
  });

  it("does not render consent checkbox on self-host", async () => {
    registrationMock.mockResolvedValueOnce({
      mode: "open",
      open: true,
      invite_required: false,
      first_account: false,
      hosted: false,
    });
    render(<RegisterPage />);

    await screen.findByRole("button", { name: /create account/i });
    expect(
      screen.queryByRole("checkbox", {
        name: /I agree to the Terms and the Privacy policy/i,
      })
    ).toBeNull();
  });
});

import { accessFor } from "../src/components/marketing/Access";
it("never promises an open trial without an open hosted instance", () => {
  const closed = { mode: "closed", open: false, invite_required: false, hosted: true };
  expect(accessFor(undefined).label).toBe("Create account");
  expect(accessFor(null).label).toBe("Check access");
  expect(accessFor(closed).href).toBe("/login");
  expect(accessFor({ ...closed, invite_required: true }).href).toBe("/waitlist");
  expect(accessFor({ ...closed, open: true }).label).toBe("Start free");
  expect(accessFor({ ...closed, mode: "open", full: true })).toEqual({ href: "/waitlist", label: "Join the waiting list" });
  expect(accessFor({ ...closed, first_account: true, open: true }).label).toBe("Set up Weirling");
});
it("does not show a signup form on registration check failure", async () => {
  registrationMock.mockRejectedValueOnce(new Error("Offline"));
  render(<RegisterPage />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Retry");
  expect(screen.queryByLabelText("Email")).toBeNull();
});

it("offers the waiting list and a code field when the beta is full", async () => {
  registrationMock.mockResolvedValueOnce({ mode: "open", open: false, full: true, invite_required: false, hosted: true });
  render(<RegisterPage />);
  expect(await screen.findByRole("link", { name: "Join the waiting list" })).toHaveAttribute("href", "/waitlist");
  expect(screen.getByLabelText("Invite code")).toBeRequired();
  expect(screen.queryByText(/No card needed/)).toBeNull();
});
