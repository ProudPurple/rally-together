"""Offline help search and assistant over the bundled help articles.

A small TF-IDF index in pure Python (no external libraries, works with no internet):
articles are split into paragraphs, tokenized, stop words removed and words reduced to a
rough stem. A query is scored against every paragraph with cosine similarity of TF-IDF
vectors. `search` ranks articles by their best paragraph; `ask` returns the best article
and the paragraph that answers the question, or says it doesn't know.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.config import help_articles_dir

STOP_WORDS = frozenset(
    """a about after all also an and any are as at be because been before being but by can
    could do does did doing for from get got had has have how i if in into is it its just me
    my of on or our out so some than that the their them then there these they this to too up
    us was we what when where which while who why will with would you your yours rally
    happen happens happened thing things need want please mean means
    """.split()
)
TOKEN_RE = re.compile(r"[a-z0-9]+")
# Below this similarity the assistant admits it has no good answer instead of guessing.
MIN_SCORE = 0.12


def stem(word: str) -> str:
    """Strip common English endings so 'verified', 'verifying' and 'verify' all match."""
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ied", "ers", "er", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if word.endswith(("y", "i")) and len(word) > 4:
        word = word[:-1]
    return word


def tokens(text: str) -> list[str]:
    """Lowercase word stems without stop words."""
    return [stem(w) for w in TOKEN_RE.findall(text.lower()) if w not in STOP_WORDS]


@dataclass(frozen=True)
class Article:
    """One help article parsed from its Markdown file."""

    slug: str
    title: str
    summary: str
    screens: tuple[str, ...]
    body: str
    paragraphs: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self, with_body: bool = False) -> dict[str, Any]:
        """Bridge shape; the body is only sent when one article is opened."""
        data: dict[str, Any] = {
            "slug": self.slug,
            "title": self.title,
            "summary": self.summary,
            "screens": list(self.screens),
        }
        if with_body:
            data["body"] = self.body
        return data


def parse_article(slug: str, text: str) -> Article:
    """Read the small front-matter block (title, summary, screens) and the Markdown body."""
    meta: dict[str, str] = {}
    body = text
    if text.startswith("---"):
        head, _, body = text[3:].partition("\n---")
        for line in head.strip().splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    body = body.strip()
    paragraphs = tuple(
        p.strip() for p in re.split(r"\n\s*\n", body) if p.strip() and not p.startswith("#")
    )
    return Article(
        slug=slug,
        title=meta.get("title", slug),
        summary=meta.get("summary", ""),
        screens=tuple(s.strip() for s in meta.get("screens", "").split(",") if s.strip()),
        body=body,
        paragraphs=paragraphs,
    )


class HelpIndex:
    """TF-IDF index over article paragraphs. Titles count three times, so they weigh more."""

    def __init__(self, articles: list[Article]) -> None:
        """Build document vectors for every paragraph."""
        self.articles = {a.slug: a for a in articles}
        self._docs: list[tuple[str, str, Counter[str]]] = []
        for a in articles:
            title_terms = tokens(f"{a.title} {a.summary}") * 3
            for para in a.paragraphs:
                self._docs.append((a.slug, para, Counter(tokens(para) + title_terms)))
        df: Counter[str] = Counter()
        for _, _, terms in self._docs:
            df.update(set(terms))
        n = len(self._docs) or 1
        self._idf = {term: math.log((1 + n) / (1 + count)) + 1 for term, count in df.items()}
        self._vectors = [self._weigh(terms) for _, _, terms in self._docs]

    def _weigh(self, terms: Counter[str]) -> dict[str, float]:
        vec = {t: (1 + math.log(c)) * self._idf.get(t, 0.0) for t, c in terms.items()}
        norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
        return {t: w / norm for t, w in vec.items()}

    def score(self, query: str) -> list[tuple[float, str, str]]:
        """(similarity, slug, paragraph) for every paragraph, best first."""
        q = self._weigh(Counter(tokens(query)))
        results = [
            (sum(w * vec.get(t, 0.0) for t, w in q.items()), slug, para)
            for (slug, para, _), vec in zip(self._docs, self._vectors, strict=True)
        ]
        return sorted(results, key=lambda r: -r[0])


@lru_cache(maxsize=1)
def load(folder: Path | None = None) -> HelpIndex:
    """Parse every article once and build the index (cached for the app's lifetime)."""
    root = folder or help_articles_dir()
    articles = [
        parse_article(p.stem, p.read_text(encoding="utf-8")) for p in sorted(root.glob("*.md"))
    ]
    return HelpIndex(articles)


def list_articles() -> list[dict[str, Any]]:
    """All articles, title order."""
    return [a.as_dict() for a in sorted(load().articles.values(), key=lambda a: a.title)]


def get_article(slug: str) -> dict[str, Any] | None:
    """One article with its body, or None."""
    article = load().articles.get(slug)
    return article.as_dict(with_body=True) if article else None


def search(text: str, limit: int = 5) -> list[dict[str, Any]]:
    """Articles ranked by their best-matching paragraph, with that paragraph as a snippet."""
    if not tokens(text):
        return []
    seen: dict[str, dict[str, Any]] = {}
    index = load()
    for score, slug, para in index.score(text):
        if score <= 0 or slug in seen:
            continue
        seen[slug] = {**index.articles[slug].as_dict(), "snippet": para, "score": round(score, 3)}
        if len(seen) == limit:
            break
    return list(seen.values())


def ask(question: str) -> dict[str, Any]:
    """Best answer paragraph for a question, or ``found: false`` when nothing is close enough."""
    best = search(question, limit=3)
    if not best or best[0]["score"] < MIN_SCORE:
        return {"found": False, "answer": None, "article": None, "related": best}
    top = best[0]
    return {
        "found": True,
        "answer": top["snippet"],
        "article": {k: top[k] for k in ("slug", "title", "summary", "screens")},
        "related": best[1:],
    }
