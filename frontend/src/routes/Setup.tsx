import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { AppState, DayPart, Mode, SetupData, Weekday } from "../api/types";
import { useToast } from "../hooks/useToast";
import { Button, TextField } from "../components/ui";
import { useFieldMessage } from "../hooks/useFieldMessage";
import { useErrorToast } from "../hooks/useApp";
import * as v from "../lib/validation";
import { Icon } from "../components/Icon";

const INTERESTS = [
  "food",
  "animals",
  "literacy",
  "kids",
  "tutoring",
  "outdoor",
  "sorting",
  "people",
  "events",
  "cleanup",
  "seniors",
  "environment",
];
const DAYS: Weekday[] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const PARTS: DayPart[] = ["morning", "afternoon", "evening"];
const STEPS = ["role", "profile", "interests", "availability", "goal", "sources"] as const;
const OPTIONAL = new Set(["interests", "availability", "goal", "sources"]);

/** First-run wizard: validated per step, optional steps skippable, replayable from Settings. */
export default function Setup() {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const heading = useRef<HTMLHeadingElement>(null);
  const [step, setStep] = useState(0);
  const [data, setData] = useState<SetupData>({
    role: "volunteer",
    display_name: "",
    email: "",
    birth_year: "",
    goal_hours: "",
    interests: [],
    availability: {},
  });
  const [errors, setErrors] = useState<Record<string, v.FieldError | string | null>>({});

  useEffect(() => {
    void api.get_profile().then(
      (p) =>
        p &&
        setData({
          role: p.role,
          display_name: p.display_name,
          email: p.email ?? "",
          birth_year: p.birth_year ?? "",
          goal_hours: p.goal_hours ?? "",
          interests: p.interests,
          availability: p.availability,
        }),
    );
  }, []);
  useEffect(() => heading.current?.focus(), [step]);

  const done = async () => {
    // Wait for the fresh app state first, or the shell still sees "setup not complete"
    // and sends the user straight back here.
    await qc.refetchQueries({ queryKey: ["app"] });
    void qc.invalidateQueries();
    toast({ tone: "ok", title: t("setup.done") });
    const app = qc.getQueryData<AppState>(["app"]);
    navigate(app?.mode === "organizer" ? "/org" : "/");
  };
  const finish = useMutation({
    mutationFn: () =>
      api.complete_setup({
        ...data,
        email: data.email || undefined,
        birth_year: data.birth_year || null,
        goal_hours: data.goal_hours || null,
      }),
    onSuccess: done,
    onError: (err) => {
      if (err instanceof ApiError && err.field) {
        setErrors({ [err.field]: err.message });
        setStep(
          ["display_name", "email", "birth_year"].includes(err.field)
            ? 1
            : err.field === "goal_hours"
              ? 4
              : step,
        );
      } else errorToast(err);
    },
  });
  const demo = useMutation({
    mutationFn: () => api.load_demo_data(),
    onSuccess: done,
    onError: errorToast,
  });

  const name = STEPS[step] ?? "role";
  const checkStep = (): boolean => {
    let found: Record<string, v.FieldError | null> = {};
    if (name === "profile")
      found = {
        display_name: v.validate(data.display_name, v.required, v.maxLength(80)),
        email: v.validate(data.email ?? "", v.email),
        birth_year: v.validate(String(data.birth_year ?? ""), v.birthYear),
      };
    if (name === "goal" && data.goal_hours)
      found = { goal_hours: v.validate(String(data.goal_hours), v.goalHours) };
    setErrors(found);
    return Object.values(found).every((x) => !x);
  };
  const next = (e?: FormEvent) => {
    e?.preventDefault();
    if (!checkStep()) return;
    if (step === STEPS.length - 1) finish.mutate();
    else setStep(step + 1);
  };
  const toggleInterest = (tag: string) =>
    setData((d) => ({
      ...d,
      interests: d.interests.includes(tag)
        ? d.interests.filter((x) => x !== tag)
        : [...d.interests, tag],
    }));
  const togglePart = (day: Weekday, part: DayPart) =>
    setData((d) => {
      const cur = d.availability[day] ?? [];
      return {
        ...d,
        availability: {
          ...d.availability,
          [day]: cur.includes(part) ? cur.filter((p) => p !== part) : [...cur, part],
        },
      };
    });

  return (
    <main id="main" className="flex min-h-screen items-center justify-center bg-page p-6 text-ink">
      <form
        onSubmit={next}
        noValidate
        className="w-full max-w-2xl rounded-xl border border-line bg-surface p-8 shadow"
      >
        <p className="text-sm text-muted">
          {t("setup.title")}: {t("setup.step", { n: step + 1, total: STEPS.length })}
        </p>
        <div className="my-3 h-2 rounded-full bg-sunken" aria-hidden="true">
          <div
            className="h-2 rounded-full bg-accent"
            style={{ width: `${((step + 1) / STEPS.length) * 100}%` }}
          />
        </div>
        <h1 ref={heading} tabIndex={-1} className="mb-6 text-2xl font-bold">
          {t(`setup.${name}.title`)}
        </h1>

        {name === "role" && (
          <fieldset className="grid gap-3 sm:grid-cols-2">
            <legend className="sr-only">{t("setup.role.title")}</legend>
            {(["volunteer", "organizer"] as Mode[]).map((r) => (
              <label
                key={r}
                className={`cursor-pointer rounded-lg border-2 p-4 ${data.role === r ? "border-accent bg-accent-soft" : "border-line"}`}
              >
                <input
                  type="radio"
                  name="role"
                  value={r}
                  checked={data.role === r}
                  onChange={() => setData({ ...data, role: r })}
                  className="mr-2"
                />
                <span className="font-semibold">{t(`setup.role.${r}`)}</span>
                <span className="mt-1 block text-sm text-muted">{t(`setup.role.${r}Help`)}</span>
              </label>
            ))}
          </fieldset>
        )}

        {name === "profile" && (
          <div className="space-y-4">
            <TextField
              label={t("setup.profile.name")}
              autoComplete="name"
              value={data.display_name}
              error={msg(errors.display_name)}
              onChange={(e) => setData({ ...data, display_name: e.target.value })}
            />
            <TextField
              label={t("setup.profile.email")}
              optional
              type="email"
              autoComplete="email"
              value={data.email ?? ""}
              error={msg(errors.email)}
              onChange={(e) => setData({ ...data, email: e.target.value })}
            />
            <TextField
              label={t("setup.profile.birthYear")}
              optional
              inputMode="numeric"
              help={t("setup.profile.birthYearHelp")}
              value={String(data.birth_year ?? "")}
              error={msg(errors.birth_year)}
              onChange={(e) => setData({ ...data, birth_year: e.target.value })}
            />
          </div>
        )}

        {name === "interests" && (
          <fieldset>
            <legend className="mb-3 text-muted">{t("setup.interests.help")}</legend>
            <div className="flex flex-wrap gap-2">
              {INTERESTS.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  aria-pressed={data.interests.includes(tag)}
                  onClick={() => toggleInterest(tag)}
                  className={`rounded-md border px-3 py-1.5 font-medium ${data.interests.includes(tag) ? "border-accent bg-accent text-accent-ink" : "border-line text-ink"}`}
                >
                  {data.interests.includes(tag) && <Icon name="check" className="mr-1 h-4 w-4" />}
                  {t(`tags.${tag}`)}
                </button>
              ))}
            </div>
          </fieldset>
        )}

        {name === "availability" && (
          <table className="w-full text-left">
            <caption className="mb-3 text-left text-muted">{t("setup.availability.help")}</caption>
            <thead>
              <tr>
                <td />
                {PARTS.map((p) => (
                  <th key={p} scope="col" className="pb-2 text-sm">
                    {t(`parts.${p}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {DAYS.map((d) => (
                <tr key={d}>
                  <th scope="row" className="py-1 pr-4 font-medium">
                    {t(`days.${d}`)}
                  </th>
                  {PARTS.map((p) => (
                    <td key={p}>
                      <input
                        type="checkbox"
                        className="h-5 w-5 accent-[var(--color-accent)]"
                        aria-label={`${t(`days.${d}`)} ${t(`parts.${p}`)}`}
                        checked={data.availability[d]?.includes(p) ?? false}
                        onChange={() => togglePart(d, p)}
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {name === "goal" && (
          <TextField
            label={t("setup.goal.hours")}
            optional
            inputMode="decimal"
            help={t("setup.goal.help")}
            value={String(data.goal_hours ?? "")}
            error={msg(errors.goal_hours)}
            onChange={(e) => setData({ ...data, goal_hours: e.target.value })}
          />
        )}

        {name === "sources" && (
          <div className="space-y-4">
            <p>{t("setup.sources.help")}</p>
            <div className="rounded-lg border border-line bg-sunken p-4">
              <Button variant="secondary" onClick={() => demo.mutate()} disabled={demo.isPending}>
                {t("setup.sources.demo")}
              </Button>
              <p className="mt-2 text-sm text-muted">{t("setup.sources.demoHelp")}</p>
            </div>
          </div>
        )}

        <div className="mt-8 flex justify-between gap-2">
          <Button
            variant="secondary"
            onClick={() => setStep(Math.max(0, step - 1))}
            disabled={step === 0}
          >
            {t("common.back")}
          </Button>
          <div className="flex gap-2">
            {OPTIONAL.has(name) && step < STEPS.length - 1 && (
              <Button variant="ghost" onClick={() => setStep(step + 1)}>
                {t("common.skip")}
              </Button>
            )}
            <Button type="submit" disabled={finish.isPending}>
              {step === STEPS.length - 1 ? t("common.finish") : t("common.next")}
            </Button>
          </div>
        </div>
      </form>
    </main>
  );
}
