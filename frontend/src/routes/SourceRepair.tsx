import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { Source, SourceHealth } from "../api/types";
import { Dialog } from "../components/Dialog";
import { Icon } from "../components/Icon";
import { Button, TextField } from "../components/ui";
import { useFieldMessage } from "../hooks/useFieldMessage";
import { useToast } from "../hooks/useToast";
import * as v from "../lib/validation";

/**
 * Repair help for a source marked "needs repair" by the health monitor. It explains what the
 * built-in test found (site changed, or Rally Together's reader is broken) and, for sources
 * read from a link, lets the user paste a corrected link; saving tries the source once.
 */
export function RepairPanel({ source, health }: { source: Source; health?: SourceHealth }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const readerOk = health ? health.self_test.ok : source.config.self_test_ok !== false;
  const hasUrl = typeof source.config.url === "string";
  return (
    <div className="mt-3 rounded-lg border border-warn bg-warn-soft p-4 text-sm">
      <p className="flex items-center gap-2 font-semibold text-warn">
        <Icon name="wrench" className="h-5 w-5 shrink-0" />
        {t("repair.title")}
      </p>
      <p className="mt-1 text-ink">
        {readerOk ? t("repair.siteChanged") : t("repair.readerBroken")}
      </p>
      {hasUrl && (
        <Button size="sm" variant="secondary" className="mt-3" onClick={() => setOpen(true)}>
          {t("repair.fixLink")}
        </Button>
      )}
      {open && <FixLinkDialog source={source} onClose={() => setOpen(false)} />}
    </div>
  );
}

function FixLinkDialog({ source, onClose }: { source: Source; onClose: () => void }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const msg = useFieldMessage();
  const [url, setUrl] = useState(String(source.config.url ?? ""));
  const [error, setError] = useState<string | undefined>();
  const save = useMutation({
    mutationFn: () => api.repair_source(source.id, { url: url.trim() }),
    onSuccess: (result) => {
      void qc.invalidateQueries();
      if (result.fixed) {
        toast({ tone: "ok", title: t("repair.fixed", { label: source.label }) });
        onClose();
      } else {
        setError(t("repair.stillBroken", { message: result.sync.error ?? "" }));
      }
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : String(err)),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const problem = v.validate(url, v.required, v.httpsUrl);
    if (problem) {
      setError(msg(problem) ?? undefined);
      return;
    }
    setError(undefined);
    save.mutate();
  };
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t("repair.fixLink")}
      description={t("repair.fixHelp", { label: source.label })}
    >
      <form onSubmit={submit} noValidate className="space-y-4">
        <TextField
          label={t("sources.url")}
          type="url"
          value={url}
          error={error}
          onChange={(e) => {
            setUrl(e.target.value);
            setError(undefined);
          }}
        />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {t("repair.saveAndTry")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
