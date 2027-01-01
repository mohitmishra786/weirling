import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Contact Weirling",
  alternates: { canonical: "/contact" },
};

export default function Layout({children}: {children: React.ReactNode}) {
  return children;
}
