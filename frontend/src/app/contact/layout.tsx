import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Contact",
  description: "Questions, bugs, privacy requests and takedowns: how to reach Weirling.",
  alternates: { canonical: "/contact" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return children;
}
