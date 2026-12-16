import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { FeedFilters } from "../api/types";
import { SourceDot } from "../components/badges";
import { OpportunityCardView } from "../components/OpportunityCardView";
import {
  Button,
  Checkbox,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
  TextField,
} from "../components/ui";

/** Discover feed: every opening from every source, with a filter panel. */
export default function Discover() {
  const { t } = useTranslation();
  const [filters, setFilters] = useState<FeedFilters>({});
  const [text, setText] = useState("");
  useEffect(() => {
    const id = window.setTimeout(() => setFilters((f) => ({ ...f, text: text || undefined })), 250);
    return () => window.clearTimeout(id);
  }, [text]);
  const facets = useQuery({ queryKey: ["facets"], queryFn: () => api.get_feed_facets() });
  const feed = useQuery({
    queryKey: ["feed", filters],
    queryFn: () => api.search_opportunities(filters),
    placeholderData: keepPreviousData,
    retry: false,
  });
  const rangeError =
    feed.error instanceof ApiError && feed.error.field === "date_to" ? feed.error.message : null;

  const toggle = <K extends "categories" | "org_ids" | "source_types">(
    key: K,
    value: NonNullable<FeedFilters[K]>[number],
  ) =>
    setFilters((f) => {
      const list = (f[key] ?? []) as (typeof value)[];
      const next = list.includes(value) ? list.filter((x) => x !== value) : [...list, value];
      return { ...f, [key]: next.length ? next : undefined };
    });

  return (
    <>
      <PageHeader title={t("discover.title")} />
      <div className="grid gap-6 lg:grid-cols-[16rem_1fr]">
        <aside
          aria-labelledby="filters-h"
          className="space-y-5 rounded-lg border border-line bg-surface p-5 shadow-card"
        >
          <h2 id="filters-h" className="text-xl">
            {t("discover.filters")}
          </h2>
          {facets.data && (
            <>
              <fieldset className="space-y-1">
                <legend className="mb-1 font-medium">{t("discover.categories")}</legend>
                {facets.data.categories.map((c) => (
                  <Checkbox
                    key={c}
                    label={c}
                    checked={filters.categories?.includes(c) ?? false}
                    onChange={() => toggle("categories", c)}
                  />
                ))}
              </fieldset>
              <fieldset className="space-y-1">
                <legend className="mb-1 font-medium">{t("discover.organizations")}</legend>
                {facets.data.organizations.map((o) => (
                  <Checkbox
                    key={o.id}
                    label={o.name}
                    checked={filters.org_ids?.includes(o.id) ?? false}
                    onChange={() => toggle("org_ids", o.id)}
                  />
                ))}
              </fieldset>
              <fieldset className="space-y-1">
                <legend className="mb-1 font-medium">{t("discover.sources")}</legend>
                {facets.data.source_types.map((s) => (
                  <Checkbox
                    key={s}
                    label={
                      <span className="inline-flex items-center gap-2">
                        <SourceDot type={s} />
                        {t(`sourceTypes.${s}`, { defaultValue: s })}
                      </span>
                    }
                    checked={filters.source_types?.includes(s) ?? false}
                    onChange={() => toggle("source_types", s)}
                  />
                ))}
              </fieldset>
            </>
          )}
          <TextField
            label={t("discover.dateFrom")}
            type="date"
            value={filters.date_from ?? ""}
            onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value || undefined }))}
          />
          <TextField
            label={t("discover.dateTo")}
            type="date"
            value={filters.date_to ?? ""}
            error={rangeError}
            onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value || undefined }))}
          />
          <Checkbox
            label={t("discover.openOnly")}
            checked={filters.open_only ?? false}
            onChange={(e) =>
              setFilters((f) => ({ ...f, open_only: e.target.checked || undefined }))
            }
          />
          <Button
            variant="secondary"
            className="w-full"
            onClick={() => {
              setFilters({});
              setText("");
            }}
          >
            {t("discover.clear")}
          </Button>
        </aside>
        <section aria-label={t("discover.search")}>
          <TextField
            label={t("discover.search")}
            type="search"
            data-search
            placeholder={t("discover.searchPlaceholder")}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <p className="mt-4 mb-3 text-sm font-medium text-muted" aria-live="polite">
            {feed.data ? t("discover.results", { count: feed.data.length }) : " "}
          </p>
          {feed.isLoading ? (
            <Loading />
          ) : feed.error && !rangeError ? (
            <ErrorState error={feed.error} onRetry={() => void feed.refetch()} />
          ) : feed.data && feed.data.length === 0 ? (
            <EmptyState
              title={t("discover.empty")}
              action={<span className="text-muted">{t("discover.emptyAction")}</span>}
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {feed.data?.map((c) => (
                <OpportunityCardView key={c.id} card={c} headingLevel={3} />
              ))}
            </div>
          )}
        </section>
      </div>
    </>
  );
}
