import type { MetadataRoute } from "next";

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || "https://weirling.com";

// Audit 11-3: sitemap of the public, indexable pages. Only URLs: Google ignores
// priority and changefreq, and trusts lastmod only when it is accurate.
export default function sitemap(): MetadataRoute.Sitemap {
  const routes = [
    "",
    "/how-it-works",
    "/sample",
    "/register",
    "/vs",
    "/vs/feedly",
    "/vs/inoreader",
    "/vs/newsblur",
    "/vs/folo",
    "/vs/readless",
    "/vs/scour",
    "/guides/feedly",
    "/guides/newsletters",
    "/contact",
    "/privacy",
    "/terms",
    "/subprocessors",
  ];
  return routes.map((path) => ({ url: `${SITE_URL}${path}` }));
}
