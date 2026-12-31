export interface Subprocessor {
  service: string;
  usedFor: string;
  dataSent: string;
  location: string;
  termsNotes: string;
}

// Built from docs/THIRD_PARTY_SERVICES.md (#182).
// Tests in frontend/tests/subprocessors-page.test.tsx verify synchronization.
export const SUBPROCESSORS: Subprocessor[] = [
  {
    service: "Anthropic Claude (optional)",
    usedFor: "Summarization, topic extraction when ANTHROPIC_API_KEY is set",
    dataSent: "Article title + text",
    location: "United States",
    termsNotes: "Commercial API terms. Off until the key is set.",
  },
  {
    service: "Groq (GPT-OSS 120B / 20B)",
    usedFor: "Summarization, topic extraction",
    dataSent: "Article title + text",
    location: "United States",
    termsNotes:
      "Content policy prohibits certain content classes; the digest/summarization use is compliant. No cold email. Summaries are cached to limit calls.",
  },
  {
    service: "xAI Grok (optional)",
    usedFor: "Summarization when XAI_API_KEY is set",
    dataSent: "Article title + text",
    location: "See docs.x.ai regions",
    termsNotes:
      "Not Groq. OpenAI-compatible API at https://api.x.ai/v1. Off until the key is set.",
  },
  {
    service: "OpenAI (optional)",
    usedFor: "Summarization when OPENAI_FALLBACK_ENABLED=true",
    dataSent: "Article title + text",
    location: "United States",
    termsNotes: "Same content-policy considerations as Groq. Disabled by default.",
  },
  {
    service: "Resend",
    usedFor: "Digest and account email delivery (hosted)",
    dataSent: "Recipient email + email content",
    location: "United States",
    termsNotes:
      "Transactional/user-requested email only: no cold or bulk marketing. Include a working unsubscribe (implemented) and, for bulk sending, a physical address and SPF/DKIM/DMARC on a sending subdomain.",
  },
  {
    service: "OVHcloud",
    usedFor: "Hosting the web app, API, workers, database and cache (hosted)",
    dataSent: "All account and reading data stored by the service",
    location: "Mumbai, India",
    termsNotes: "Infrastructure provider: processes data only to run the service.",
  },
  {
    service: "Cloudflare",
    usedFor: "DNS, network and off-site backups (hosted)",
    dataSent: "Traffic in transit, request metadata (IP address, pages requested), encrypted backups",
    location: "Global network",
    termsNotes:
      "The hosted site can load Cloudflare Web Analytics to report page URLs and browser performance timings. Backups are encrypted before upload.",
  },
  {
    service: "Lemon Squeezy / Paddle",
    usedFor: "Merchant of record & subscription billing (hosted)",
    dataSent: "Customer email, country, billing token",
    location: "United States / UK",
    termsNotes:
      "Merchant of record processes payment data directly; card details never touch Weirling servers.",
  },
  {
    service: "Browserless / Chrome",
    usedFor: "Headless rendering of JS-heavy pages",
    dataSent: "Target URL",
    location: "Operator host",
    termsNotes:
      "Runs in the operator's own container. Fetching respects robots.txt and the honest-bot posture.",
  },
];
