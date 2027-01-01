import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Create a Weirling account",
  alternates: { canonical: "/register" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return children;
}
