import { InviteInstructions, ReaderStudy } from "../../components/marketing/Access";
import type { Metadata } from "next";
import { MarketingShell } from "../../components/marketing/MarketingShell";

export const metadata: Metadata = {
  title: "Hosted Weirling: early access",
  description: "Check hosted availability or request an invitation to Weirling.",
  alternates: { canonical: "/waitlist" },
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
