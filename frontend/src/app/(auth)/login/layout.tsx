import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Sign in",
  description: "Sign in to read today's digest.",
  alternates: { canonical: "/login" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return children;
}
