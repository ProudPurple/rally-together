/**
 * Browser mock for help. It scores paragraphs by shared words, a simpler stand-in for the
 * Python TF-IDF assistant in backend/services/help_assistant.py, over the same articles.
 */
import { ARTICLES } from "../help/articles";
import type { Envelope, HelpHit, RallyBridge } from "./types";

const ok = <T>(data: T): Envelope<T> => ({ ok: true, data });
const STOP = new Set(
  "a an and are can do does for how i in is it me my of on or the to what when where who why with you your rally".split(
    " ",
  ),
);
const words = (s: string) =>
  (s.toLowerCase().match(/[a-z0-9]+/g) ?? [])
    .filter((w) => !STOP.has(w))
    .map((w) => w.replace(/(ing|ied|ies|ed|es|s)$/, ""));

function search(text: string): HelpHit[] {
  const q = new Set(words(text));
  if (q.size === 0) return [];
  const hits: HelpHit[] = [];
  for (const a of ARTICLES) {
    const titleWords = new Set(words(`${a.title} ${a.summary}`));
    let best = { score: 0, snippet: "" };
    for (const para of a.body.split(/\n\s*\n/).filter((p) => !p.startsWith("#"))) {
      const pw = new Set(words(para));
      let score = 0;
      q.forEach((w) => {
        if (pw.has(w)) score += 1;
        if (titleWords.has(w)) score += 1.5;
      });
      if (score > best.score) best = { score, snippet: para.trim() };
    }
    if (best.score > 0)
      hits.push({
        ...a,
        body: undefined,
        snippet: best.snippet,
        score: best.score / (q.size * 2.5),
      });
  }
  return hits.sort((x, y) => y.score - x.score).slice(0, 5);
}

/** Help half of the mock bridge. */
export const helpMock: Pick<
  RallyBridge,
  "list_help_articles" | "get_help_article" | "search_help" | "ask_help"
> = {
  list_help_articles: async () => ok(ARTICLES.map((a) => ({ ...a, body: undefined }))),
  get_help_article: async (slug) => {
    const a = ARTICLES.find((x) => x.slug === slug);
    return a
      ? ok(a)
      : {
          ok: false,
          error: { code: "NOT_FOUND", message: "That help article was not found.", field: null },
        };
  },
  search_help: async (text) => ok(search(text)),
  ask_help: async (question) => {
    if (question.length > 300)
      return {
        ok: false,
        error: { code: "TOO_LONG", message: "Question is too long.", field: "question" },
      };
    const hits = search(question);
    const top = hits[0];
    if (!top || top.score < 0.3)
      return ok({ found: false, answer: null, article: null, related: hits });
    return ok({
      found: true,
      answer: top.snippet,
      article: { slug: top.slug, title: top.title, summary: top.summary, screens: top.screens },
      related: hits.slice(1),
    });
  },
};
