// Fetches the admin-configured site metadata and applies it to the document
// at runtime: <title>, meta description, and Open Graph / Twitter tags. This
// makes the admin panel's "Site Metadata" section actually take effect in the
// browser tab and in link-share previews.
//
// NOTE: this is client-side injection. It updates the tab title and tags for
// real users and for crawlers that execute JavaScript. For crawlers that only
// read the initial HTML, the static tags in index.html are the fallback.
import type { SiteMetadata } from "@/types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

function setMeta(attr: "name" | "property", key: string, content: string) {
  if (!content) return;
  let el = document.head.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`);
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute("content", content);
}

export async function applySiteMetadata(): Promise<void> {
  try {
    const res = await fetch(`${BASE_URL}/api/site-metadata`);
    if (!res.ok) return;
    const m = (await res.json()) as SiteMetadata;

    if (m.title) document.title = m.title;
    setMeta("name", "description", m.description);
    setMeta("property", "og:title", m.og_title || m.title);
    setMeta("property", "og:description", m.og_description || m.description);
    setMeta("property", "og:site_name", m.site_name);
    if (m.og_image) setMeta("property", "og:image", m.og_image);
    setMeta("name", "twitter:card", m.twitter_card || "summary_large_image");
    setMeta("name", "twitter:title", m.og_title || m.title);
    setMeta("name", "twitter:description", m.og_description || m.description);
    if (m.og_image) setMeta("name", "twitter:image", m.og_image);
  } catch {
    // Metadata is non-critical; fall back to whatever index.html ships with.
  }
}
