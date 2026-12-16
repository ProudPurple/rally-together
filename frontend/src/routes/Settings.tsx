import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Settings as SettingsT } from "../api/types";
import { Button, Card, Checkbox, Loading, PageHeader, SelectField } from "../components/ui";
import { useErrorToast } from "../hooks/useApp";
import { BackupCard, DemoCard, DiagnosticsCard } from "./SettingsData";

/** Settings: appearance and accessibility, sync, profile, backup, demo mode, diagnostics. */
export default function Settings() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const errorToast = useErrorToast();
  const navigate = useNavigate();
  const { data } = useQuery({ queryKey: ["settings"], queryFn: () => api.get_settings() });
  const update = useMutation({
    mutationFn: (patch: Partial<SettingsT>) => api.update_settings(patch),
    onSuccess: (s) => qc.setQueryData(["settings"], s),
    onError: errorToast,
  });
  if (!data) return <Loading />;
  return (
    <>
      <PageHeader title={t("settings.title")} />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Card aria-labelledby="appearance-h">
          <h2 id="appearance-h" className="mb-4 text-2xl">
            {t("settings.appearance")}
          </h2>
          <div className="space-y-4">
            <SelectField
              label={t("settings.theme")}
              value={data.theme}
              onChange={(e) => update.mutate({ theme: e.target.value as SettingsT["theme"] })}
            >
              {(["light", "dark", "contrast"] as const).map((x) => (
                <option key={x} value={x}>
                  {t(`settings.themes.${x}`)}
                </option>
              ))}
            </SelectField>
            <div className="flex flex-col gap-1">
              <label htmlFor="text-size" className="font-medium">
                {t("settings.textSize")}: {data.text_size}%
              </label>
              <input
                id="text-size"
                type="range"
                min={100}
                max={150}
                step={10}
                value={data.text_size}
                onChange={(e) => update.mutate({ text_size: Number(e.target.value) })}
                className="accent-[var(--color-accent)]"
              />
            </div>
            <Checkbox
              label={t("settings.reducedMotion")}
              checked={data.reduced_motion}
              onChange={(e) => update.mutate({ reduced_motion: e.target.checked })}
            />
            <Checkbox
              label={t("settings.readableFont")}
              help={t("settings.readableFontHelp")}
              checked={data.readable_font}
              onChange={(e) => update.mutate({ readable_font: e.target.checked })}
            />
            <Checkbox
              label={t("settings.focusAlways")}
              help={t("settings.focusAlwaysHelp")}
              checked={data.focus_always}
              onChange={(e) => update.mutate({ focus_always: e.target.checked })}
            />
            <Checkbox
              label={t("settings.mobileView")}
              help={t("settings.mobileViewHelp")}
              checked={data.mobile_view}
              onChange={(e) => update.mutate({ mobile_view: e.target.checked })}
            />
            <SelectField
              label={t("settings.language")}
              value={data.language}
              onChange={(e) => update.mutate({ language: e.target.value as SettingsT["language"] })}
            >
              {(["en", "es"] as const).map((x) => (
                <option key={x} value={x}>
                  {t(`settings.languages.${x}`)}
                </option>
              ))}
            </SelectField>
          </div>
        </Card>
        <div className="space-y-6">
          <Card aria-labelledby="sync-h">
            <h2 id="sync-h" className="mb-4 text-2xl">
              {t("settings.sync")}
            </h2>
            <SelectField
              label={t("settings.syncInterval")}
              value={data.sync_interval_minutes}
              onChange={(e) => update.mutate({ sync_interval_minutes: Number(e.target.value) })}
            >
              {[15, 30, 60, 120, 240].map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </SelectField>
            <div className="mt-4">
              <Checkbox
                label={t("settings.desktopAlerts")}
                help={t("settings.desktopAlertsHelp")}
                checked={data.desktop_alerts}
                onChange={(e) => update.mutate({ desktop_alerts: e.target.checked })}
              />
            </div>
          </Card>
          <Card aria-labelledby="profile-h">
            <h2 id="profile-h" className="mb-4 text-2xl">
              {t("settings.profile")}
            </h2>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => navigate("/setup")}>
                {t("settings.replaySetup")}
              </Button>
            </div>
          </Card>
          <BackupCard />
          <DemoCard />
          <DiagnosticsCard />
        </div>
      </div>
    </>
  );
}
