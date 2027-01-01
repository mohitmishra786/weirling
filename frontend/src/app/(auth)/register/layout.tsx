import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Create a free account",
  description: "Sign up for Weirling with an email address. Free while in beta, no card needed.",
  alternates: { canonical: "/register" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return children;
}
