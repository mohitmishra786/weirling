import { headers } from "next/headers";
import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono, Playfair_Display, Source_Serif_4 } from "next/font/google";
import "../styles/globals.css";
import { ServiceWorkerRegister } from "../components/ServiceWorkerRegister";
import { InstallPrompt } from "../components/InstallPrompt";
import { PageSpeedReporter } from "../components/PageSpeedReporter";

// Fonts are downloaded at build time and served from this origin (next/font):
// no render-blocking third-party stylesheet, no request to Google per visit.
// Source Serif 4 is the successor of Source Serif Pro.
const sans = Inter({ subsets: ["latin"], variable: "--nf-sans", display: "swap" });
// Only the landing page's families are preloaded; the reader's serif and the
// code font load when a page uses them.
const serif = Source_Serif_4({
  subsets: ["latin"],
  preload: false,
  style: ["normal", "italic"],
  variable: "--nf-serif",
  display: "swap",
});
const display = Playfair_Display({
  subsets: ["latin"],
  style: ["italic"],
  variable: "--nf-display",
  display: "swap",
});
const mono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--nf-mono",
  display: "swap",
  preload: false,
});

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || "https://weirling.com";

// What people search for, in words they use, short enough for a search result.
const TAGLINE = "RSS reader with a short daily digest";
const DESCRIPTION =
  "Follow blogs, Substack, YouTube and research papers. Weirling turns them into one short daily digest, ranked by how you read. Free in beta, open source.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: `Weirling: ${TAGLINE}`,
    template: "%s | Weirling",
  },
  description: DESCRIPTION,
  applicationName: "Weirling",
  keywords: [
    "RSS reader",
    "self-hosted RSS reader",
    "open source Feedly alternative",
    "personalized news aggregator",
    "behavioral content ranking",
    "AI news digest",
    "newsletter aggregator",
  ],
  manifest: "/manifest.json",
  appleWebApp: { capable: true, statusBarStyle: "default", title: "Weirling" },
  alternates: { canonical: "/" },
  // No title or description here: Next fills in each page's own, so a shared
  // link to a guide isn't labelled as the home page. The picture is
  // opengraph-image.tsx.
  openGraph: { type: "website", siteName: "Weirling" },
  twitter: { card: "summary_large_image" },
  icons: {
    // SVG for modern browsers; PNG/ICO because Safari (tab icon, pinned tabs)
    // and older browsers don't use SVG favicons and fall back to
    // /favicon.ico, which didn't exist, so they kept a cached old icon.
    // ?v=3 makes browsers drop the cached triangle.
    icon: [
      { url: "/icon.svg?v=3", type: "image/svg+xml" },
      { url: "/favicon-32.png?v=3", sizes: "32x32", type: "image/png" },
      { url: "/favicon.ico?v=3", sizes: "16x16 32x32" },
    ],
    apple: [{ url: "/apple-touch-icon.png?v=3", sizes: "180x180", type: "image/png" }],
  },
};

// Tells search engines the site's name and logo, and what the app is (11-7).
const STRUCTURED_DATA = {
  "@context": "https://schema.org",
  "@graph": [
    { "@type": "WebSite", "@id": `${SITE_URL}/#site`, name: "Weirling", url: `${SITE_URL}/` },
    {
      "@type": "Organization",
      "@id": `${SITE_URL}/#org`,
      name: "Weirling",
      url: `${SITE_URL}/`,
      logo: `${SITE_URL}/icon-512.png`,
      sameAs: ["https://github.com/mohitmishra786/weirling"],
    },
    {
      "@type": "SoftwareApplication",
      name: "Weirling",
      applicationCategory: "UtilitiesApplication",
      operatingSystem: "Web",
      description: DESCRIPTION,
      offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
      url: `${SITE_URL}/`,
      publisher: { "@id": `${SITE_URL}/#org` },
    },
  ],
};

export const viewport: Viewport = {
  themeColor: "#0a0a0a",
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
};

// The CSP middleware sets a per-request nonce; the JSON-LD script must carry
// it, or a nonce-based CSP blocks the inline script tag (#187).
export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  return (
    <html
      lang="en"
      // Always dark, like the landing page (#159).
      className={`dark ${sans.variable} ${serif.variable} ${display.variable} ${mono.variable}`}
    >
      <body>
        <script
          type="application/ld+json"
          nonce={nonce}
          dangerouslySetInnerHTML={{ __html: JSON.stringify(STRUCTURED_DATA) }}
        />
        <ServiceWorkerRegister />
        <InstallPrompt />
        <PageSpeedReporter />
        {children}
      </body>
    </html>
  );
}
