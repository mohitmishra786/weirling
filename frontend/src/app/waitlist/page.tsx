import { InviteInstructions, ReaderStudy } from "../../components/marketing/Access";
import type { Metadata } from "next";
import { MarketingShell } from "../../components/marketing/MarketingShell";

export const metadata: Metadata = {
  title: "Get access",
  description: "Join Weirling, or the waiting list when the beta is full.",
  alternates: { canonical: "/waitlist" },
  // A short signpost that changes with availability; /register is the page to find.
  robots: { index: false, follow: true },
};

export default function Waitlist() {
  return (
    <MarketingShell>
      <article className="prose-reader">
        <h1>Get access to Weirling</h1>
        <InviteInstructions />
        <ReaderStudy />
        <p>Already registered? <a href="/login">Sign in</a></p>
      </article>
    </MarketingShell>
  );
}
