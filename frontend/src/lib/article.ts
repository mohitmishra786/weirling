// Turns a stored article body into HTML for the reader. Bodies are either
// HTML from the feed or plain text (video descriptions, extracted pages).

const BLOCK_TAG = /<(?:p|div|h[1-6]|ul|ol|blockquote|figure|pre|table)\b/i;
const RULE = /^[\s\-_=*~#.]{3,}$/;
const LIST_ITEM = /^\s*[-*•‣▪●]\s+/;
const URL_IN_TEXT = /https?:\/\/[^\s<>"']+/g;

const escapeHtml = (text: string) =>
  text.replace(/&(?!(?:#\d+|#x[\da-f]+|\w+);)/gi, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const normalize = (text: string) => text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

/** Links in text become links, shown short: "youtube.com/watch…". */
function linkify(line: string): string {
  let out = "";
  let from = 0;
  for (const match of line.matchAll(URL_IN_TEXT)) {
    const url = match[0].replace(/[.,;:!?)\]]+$/, "");
    const shown = url.replace(/^https?:\/\/(?:www\.)?/, "").replace(/\/$/, "");
    out += escapeHtml(line.slice(from, match.index));
    out += `<a href="${escapeHtml(url)}">${escapeHtml(shown.length > 42 ? `${shown.slice(0, 41)}…` : shown)}</a>`;
    from = match.index + url.length;
  }
  return out + escapeHtml(line.slice(from));
}

function plainTextToHtml(text: string, title: string): string {
  const titleKey = normalize(title);
  const html: string[] = [];
  let paragraph: string[] = [];
  let list: string[] = [];
  const flush = () => {
    if (paragraph.length) html.push(`<p>${paragraph.join("<br/>")}</p>`);
    if (list.length) html.push(`<ul>${list.map((item) => `<li>${item}</li>`).join("")}</ul>`);
    paragraph = [];
    list = [];
  };
  for (const raw of text.replace(/[\u200b\u200e\u200f\u2060\ufeff]/g, "").split(/\r?\n/)) {
    const line = raw.trim();
    // Separator lines, and the title repeated under itself, carry nothing.
    if (!line || RULE.test(line) || normalize(line) === titleKey) {
      flush();
      continue;
    }
    if (LIST_ITEM.test(line)) {
      if (paragraph.length) flush();
      list.push(linkify(line.replace(LIST_ITEM, "")));
    } else {
      if (list.length) flush();
      paragraph.push(linkify(line));
    }
  }
  flush();
  // A description that opens with the channel's own address starts at its text.
  while (html.length > 1 && /^<p><a [^>]*>[^<]*<\/a><\/p>$/.test(html[0])) html.shift();
  return html.join("");
}

/** Unsanitized: pass the result through sanitizeHtml before rendering. */
export function articleToHtml(fullText: string | null | undefined, title: string): string {
  const text = (fullText ?? "").trim();
  if (!text) return "";
  if (BLOCK_TAG.test(text)) return text;
  // Inline markup only (links, emphasis): keep it, add the paragraphs.
  if (/<\/?(?:a|b|i|em|strong|code|br|span|img)\b[^>]*>/i.test(text)) {
    return text
      .split(/\n{2,}/)
      .map((p) => `<p>${p.trim().replace(/\n/g, "<br/>")}</p>`)
      .join("");
  }
  return plainTextToHtml(text, title);
}

/** Videos have no reading time worth showing: their text is a description. */
export function isVideo(url: string): boolean {
  try {
    const host = new URL(url).hostname.replace(/^(?:www|m)\./, "");
    return host === "youtube.com" || host === "youtu.be" || host === "vimeo.com";
  } catch {
    return false;
  }
}
