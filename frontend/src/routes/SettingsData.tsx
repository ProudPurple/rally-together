import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { Dialog } from "../components/Dialog";
import { Button, Card, TextField } from "../components/ui";
import { useAppState, useErrorToast } from "../hooks/useApp";
import { useToast } from "../hooks/useToast";

const MIN_PASSWORD = 8;

/** Demo mode switch (on loads the fictional data, off removes it) and reset. */
export function DemoCard() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const navigate = useNavigate();
  const { data: app } = useAppState();
  const [confirm, setConfirm] = useState<"off" | "reset" | null>(null);
  const demoOn = !!app?.demo;
  const toggle = useMutation({
    mutationFn: (on: boolean) => api.set_demo_mode(on),
    onSuccess: async (on) => {
      toast({ tone: "ok", title: on ? t("settings.demoOn") : t("settings.demoOff") });
      await qc.invalidateQueries();
      if (!on) navigate("/setup");
    },
    onError: errorToast,
  });
  const reset = useMutation({
    mutationFn: () => api.reset_demo_data(),
    onSuccess: () => {
      toast({ tone: "ok", title: t("settings.demoLoaded") });
      void qc.invalidateQueries();
    },
    onError: errorToast,
  });
  const canSwitch = demoOn || !app?.has_profile;
  return (
    <Card aria-labelledby="demo-h">
      <h2 id="demo-h" className="mb-2 text-2xl">
        {t("settings.demo")}
      </h2>
      <p className="mb-4 text-sm text-muted">{t("settings.demoHelp")}</p>
      <div className="mb-4 flex items-center justify-between gap-4">
        <span id="demo-switch-label" className="font-medium">
          {t("settings.demoMode")}
        </span>
        <button
          type="button"
          role="switch"
          aria-checked={demoOn}
          aria-labelledby="demo-switch-label"
          disabled={!canSwitch || toggle.isPending}
          onClick={() => (demoOn ? setConfirm("off") : toggle.mutate(true))}
          className={`relative h-7 w-12 shrink-0 rounded-full border-2 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
            demoOn ? "border-accent bg-accent" : "border-field bg-sunken"
          }`}
        >
          <span
            aria-hidden="true"
            className={`absolute top-0.5 h-5 w-5 rounded-full bg-surface shadow transition-all ${
              demoOn ? "left-[1.4rem]" : "left-0.5"
            }`}
          />
          <span className="sr-only">{demoOn ? t("settings.on") : t("settings.off")}</span>
        </button>
      </div>
      {!canSwitch && <p className="mb-4 text-sm text-muted">{t("settings.demoOwnData")}</p>}
      {demoOn && (
        <Button variant="secondary" onClick={() => setConfirm("reset")}>
          {t("settings.resetDemo")}
        </Button>
      )}
      <Dialog
        open={confirm !== null}
        onOpenChange={(o) => !o && setConfirm(null)}
        title={confirm === "off" ? t("settings.demoOffTitle") : t("settings.resetDemo")}
        description={confirm === "off" ? t("settings.demoOffConfirm") : t("settings.resetConfirm")}
      >
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirm(null)}>
            {t("common.cancel")}
          </Button>
          <Button
            variant="danger"
            onClick={() => {
              if (confirm === "off") toggle.mutate(false);
              else reset.mutate();
              setConfirm(null);
            }}
          >
            {confirm === "off" ? t("settings.demoOffAction") : t("settings.resetDemo")}
          </Button>
        </div>
      </Dialog>
    </Card>
  );
}

/** Encrypted backup to one file, and restore from one (with a confirmation first). */
export function BackupCard() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const [backupPw, setBackupPw] = useState("");
  const [restorePw, setRestorePw] = useState("");
  const [errors, setErrors] = useState<{ backup?: string; restore?: string }>({});
  const [confirm, setConfirm] = useState(false);
  const message = (err: unknown) => (err instanceof ApiError ? err.message : String(err));

  const save = useMutation({
    mutationFn: () => api.backup_data(backupPw),
    onSuccess: (r) => {
      if (r.cancelled) return;
      setBackupPw("");
      toast({ tone: "ok", title: t("settings.backupSaved", { path: r.path ?? "" }) });
    },
    onError: (err) => setErrors({ backup: message(err) }),
  });
  const restore = useMutation({
    mutationFn: () => api.restore_data(restorePw),
    onSuccess: (r) => {
      if (r.cancelled) return;
      setRestorePw("");
      toast({ tone: "ok", title: t("settings.restored") });
      void qc.invalidateQueries();
    },
    onError: (err) => setErrors({ restore: message(err) }),
  });

  const submitBackup = (e: FormEvent) => {
    e.preventDefault();
    if (backupPw.length < MIN_PASSWORD) {
      setErrors({ backup: t("errors.PASSWORD_LENGTH", { min: MIN_PASSWORD }) });
      return;
    }
    setErrors({});
    save.mutate();
  };
  const submitRestore = (e: FormEvent) => {
    e.preventDefault();
    if (!restorePw) {
      setErrors({ restore: t("errors.REQUIRED") });
      return;
    }
    setErrors({});
    setConfirm(true);
  };

  return (
    <Card aria-labelledby="backup-h">
      <h2 id="backup-h" className="mb-2 text-2xl">
        {t("settings.backup")}
      </h2>
      <p className="mb-4 text-sm text-muted">{t("settings.backupHelp")}</p>
      <form onSubmit={submitBackup} noValidate className="mb-5 flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1">
          <TextField
            label={t("settings.backupPassword")}
            type="password"
            autoComplete="new-password"
            help={t("settings.backupPasswordHelp")}
            value={backupPw}
            error={errors.backup}
            onChange={(e) => setBackupPw(e.target.value)}
          />
        </div>
        <Button type="submit" disabled={save.isPending}>
          {t("settings.backupAction")}
        </Button>
      </form>
      <form
        onSubmit={submitRestore}
        noValidate
        className="flex flex-wrap items-end gap-2 border-t border-line pt-4"
      >
        <div className="min-w-0 flex-1">
          <TextField
            label={t("settings.restorePassword")}
            type="password"
            autoComplete="current-password"
            value={restorePw}
            error={errors.restore}
            onChange={(e) => setRestorePw(e.target.value)}
          />
        </div>
        <Button type="submit" variant="secondary" disabled={restore.isPending}>
          {t("settings.restoreAction")}
        </Button>
      </form>
      <Dialog
        open={confirm}
        onOpenChange={setConfirm}
        title={t("settings.restoreTitle")}
        description={t("settings.restoreConfirm")}
      >
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirm(false)}>
            {t("common.cancel")}
          </Button>
          <Button
            variant="danger"
            onClick={() => {
              setConfirm(false);
              restore.mutate();
            }}
          >
            {t("settings.restoreAction")}
          </Button>
        </div>
      </Dialog>
    </Card>
  );
}

/** Copy diagnostics to the clipboard (secrets are masked by the backend). */
export function DiagnosticsCard() {
  const { t } = useTranslation();
  const toast = useToast();
  const errorToast = useErrorToast();
  const { data: app } = useAppState();
  const [text, setText] = useState("");
  const copy = useMutation({
    mutationFn: () => api.get_diagnostics(),
    onSuccess: async ({ text: report }) => {
      setText(report);
      try {
        await navigator.clipboard.writeText(report);
        toast({ tone: "ok", title: t("settings.diagnosticsCopied") });
      } catch {
        toast({ tone: "info", title: t("settings.diagnosticsShown") });
      }
    },
    onError: errorToast,
  });
  return (
    <Card aria-labelledby="diag-h">
      <h2 id="diag-h" className="mb-2 text-2xl">
        {t("settings.diagnostics")}
      </h2>
      <p className="mb-4 text-sm text-muted">{t("settings.diagnosticsHelp")}</p>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => copy.mutate()} disabled={copy.isPending}>
          {t("settings.copyDiagnostics")}
        </Button>
        <Button variant="ghost" onClick={() => void api.send_test_event().catch(errorToast)}>
          {t("settings.testEvent")}
        </Button>
      </div>
      {text && (
        <label className="mt-4 block">
          <span className="sr-only">{t("settings.diagnostics")}</span>
          <textarea
            readOnly
            value={text}
            rows={8}
            className="w-full rounded-md border border-field bg-sunken p-3 font-mono text-xs text-ink"
          />
        </label>
      )}
      <p className="mt-3 text-sm text-muted">
        {t("settings.version", { version: app?.version ?? "" })}
      </p>
    </Card>
  );
}
