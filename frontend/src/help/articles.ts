/**
 * The bundled help articles, parsed once. Python's help assistant reads the same Markdown
 * files, so the UI and the backend always agree on what Help says.
 */
import type { HelpArticle } from "../api/types";

const files = import.meta.glob("./articles/*.md", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

/** Split the small front-matter block (title, summary, screens) from the Markdown body. */
export function parseArticle(slug: string, text: string): Required<HelpArticle> {
  const meta: Record<string, string> = {};
  let body = text;
  if (text.startsWith("---")) {
    const end = text.indexOf("\n---", 3);
    text
      .slice(3, end)
      .trim()
      .split("\n")
      .forEach((line) => {
        const at = line.indexOf(":");
        if (at > 0) meta[line.slice(0, at).trim()] = line.slice(at + 1).trim();
      });
    body = text.slice(end + 4);
  }
  return {
    slug,
    title: meta.title ?? slug,
    summary: meta.summary ?? "",
    screens: (meta.screens ?? "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
    body: body.trim(),
  };
}

/** Every article, by title. */
export const ARTICLES: Required<HelpArticle>[] = Object.entries(files)
  .map(([path, text]) => parseArticle(path.replace(/^.*\/(.+)\.md$/, "$1"), text))
  .sort((a, b) => a.title.localeCompare(b.title));

/** The article for a route: the longest matching screen prefix wins ("/org/kiosk" over "/org"). */
export function articleForPath(path: string): Required<HelpArticle> | undefined {
  let best: { a: Required<HelpArticle>; len: number } | undefined;
  for (const a of ARTICLES)
    for (const s of a.screens) {
      const hit = s === "/" ? path === "/" : path === s || path.startsWith(`${s}/`);
      if (hit && (!best || s.length > best.len)) best = { a, len: s.length };
    }
  return best?.a;
}
