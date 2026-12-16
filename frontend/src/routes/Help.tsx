import { useMutation, useQuery } from "@tanstack/react-query";
import { Fragment, useState, type FormEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { HelpArticle } from "../api/types";
import { useTour } from "../hooks/useTour";
import { Button, Card, ErrorState, Loading, PageHeader, TextField } from "../components/ui";
import { articleForPath } from "../help/articles";

/** Bold `**text**` and quoted UI names inside one line of article text. */
function inline(text: string): ReactNode {
  return text
    .split(/(\*\*[^*]+\*\*)/g)
    .map((part, i) =>
      part.startsWith("**") ? (
        <strong key={i}>{part.slice(2, -2)}</strong>
      ) : (
        <Fragment key={i}>{part}</Fragment>
      ),
    );
}

/**
 * Renders the small Markdown subset the articles use (## headings, paragraphs, "- " and
 * "1. " lists) as React elements, so no HTML string is ever injected.
 */
function ArticleBody({ body }: { body: string }) {
  const blocks = body
    .split(/\n\s*\n/)
    .map((b) => b.trim())
    .filter(Boolean);
  return (
    <div className="space-y-3 leading-relaxed">
      {blocks.map((block, i) => {
        if (block.startsWith("## "))
          return (
            <h3 key={i} className="pt-2 text-xl font-semibold">
              {block.slice(3)}
            </h3>
          );
        const lines = block.split("\n");
        if (lines.every((l) => l.startsWith("- ")))
          return (
            <ul key={i} className="list-disc space-y-1 pl-6">
              {lines.map((l) => (
                <li key={l}>{inline(l.slice(2))}</li>
              ))}
            </ul>
          );
        if (lines.every((l) => /^\d+\. /.test(l)))
          return (
            <ol key={i} className="list-decimal space-y-1 pl-6">
              {lines.map((l) => (
                <li key={l}>{inline(l.replace(/^\d+\. /, ""))}</li>
              ))}
            </ol>
          );
        return <p key={i}>{inline(block.replace(/\n/g, " "))}</p>;
      })}
    </div>
  );
}

function ArticleView({ slug }: { slug: string }) {
  const { t } = useTranslation();
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["helpArticle", slug],
    queryFn: () => api.get_help_article(slug),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  return (
    <Card as="article" aria-labelledby="article-h">
      <Link
        to="/help"
        className="mb-3 inline-block text-sm font-semibold text-accent hover:underline"
      >
        {t("help.allArticles")}
      </Link>
      <h2 id="article-h" className="mb-1 text-3xl">
        {data.title}
      </h2>
      <p className="mb-5 text-muted">{data.summary}</p>
      <ArticleBody body={data.body ?? ""} />
    </Card>
  );
}

function ArticleLink({ a, snippet }: { a: HelpArticle; snippet?: string }) {
  return (
    <li>
      <Link
        to={`/help?article=${a.slug}`}
        className="block rounded-lg border border-line bg-surface p-4 hover:border-accent hover:bg-accent-soft"
      >
        <span className="block font-semibold text-ink">{a.title}</span>
        <span className="block text-sm text-muted">{snippet ?? a.summary}</span>
      </Link>
    </li>
  );
}

function Ask() {
  const { t } = useTranslation();
  const [question, setQuestion] = useState("");
  const [error, setError] = useState<string | null>(null);
  const ask = useMutation({ mutationFn: (q: string) => api.ask_help(q) });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!question.trim()) {
      setError(t("errors.REQUIRED"));
      return;
    }
    setError(null);
    ask.mutate(question.trim());
  };
  const result = ask.data;
  return (
    <Card aria-labelledby="ask-h">
      <h2 id="ask-h" className="mb-1 text-2xl">
        {t("help.askTitle")}
      </h2>
      <p className="mb-3 text-sm text-muted">{t("help.askHelp")}</p>
      <form onSubmit={submit} noValidate className="flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1">
          <TextField
            label={t("help.question")}
            value={question}
            maxLength={300}
            error={error}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </div>
        <Button type="submit" disabled={ask.isPending}>
          {t("help.ask")}
        </Button>
      </form>
      <div aria-live="polite" className="mt-4">
        {result &&
          (result.found && result.article ? (
            <div className="rounded-lg bg-sunken p-4">
              <p className="mb-2">{result.answer}</p>
              <Link
                to={`/help?article=${result.article.slug}`}
                className="text-sm font-semibold text-accent hover:underline"
              >
                {t("help.readMore", { title: result.article.title })}
              </Link>
            </div>
          ) : (
            <p className="text-muted">{t("help.noAnswer")}</p>
          ))}
      </div>
    </Card>
  );
}

/** Help: the article for the screen you came from, search, a question box and tour replay. */
export default function Help() {
  const { t } = useTranslation();
  const tour = useTour();
  const [params] = useSearchParams();
  const [text, setText] = useState("");
  const from = params.get("from");
  const slug = params.get("article") ?? (from ? articleForPath(from)?.slug : undefined);
  const articles = useQuery({
    queryKey: ["helpArticles"],
    queryFn: () => api.list_help_articles(),
  });
  const hits = useQuery({
    queryKey: ["helpSearch", text],
    queryFn: () => api.search_help(text),
    enabled: text.trim().length > 1,
  });

  return (
    <>
      <PageHeader
        title={t("help.title")}
        actions={
          <Button variant="secondary" onClick={tour.start}>
            {t("tour.replay")}
          </Button>
        }
      />
      <div className="grid gap-6 xl:grid-cols-[1fr_22rem]">
        <div className="space-y-6">
          {slug ? (
            <ArticleView slug={slug} />
          ) : (
            <Card aria-labelledby="articles-h">
              <h2 id="articles-h" className="mb-3 text-2xl">
                {t("help.articles")}
              </h2>
              {articles.isLoading ? (
                <Loading />
              ) : articles.error || !articles.data ? (
                <ErrorState error={articles.error} onRetry={() => void articles.refetch()} />
              ) : (
                <ul className="grid gap-3 md:grid-cols-2">
                  {articles.data.map((a) => (
                    <ArticleLink key={a.slug} a={a} />
                  ))}
                </ul>
              )}
            </Card>
          )}
        </div>
        <div className="space-y-6">
          <Card aria-labelledby="search-h">
            <h2 id="search-h" className="mb-3 text-2xl">
              {t("help.searchTitle")}
            </h2>
            <TextField
              label={t("help.search")}
              type="search"
              data-search
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <div aria-live="polite" className="mt-3">
              {text.trim().length > 1 &&
                (hits.data?.length ? (
                  <ul className="space-y-2">
                    {hits.data.map((h) => (
                      <ArticleLink key={h.slug} a={h} snippet={h.snippet} />
                    ))}
                  </ul>
                ) : hits.data ? (
                  <p className="text-sm text-muted">{t("help.noResults")}</p>
                ) : null)}
            </div>
          </Card>
          <Ask />
        </div>
      </div>
    </>
  );
}
