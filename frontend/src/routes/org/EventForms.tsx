import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../../api/client";
import type { EventDetail, EventShift } from "../../api/types";
import { Dialog } from "../../components/Dialog";
import { Button, TextField } from "../../components/ui";
import { useFieldMessage } from "../../hooks/useFieldMessage";
import { useToast } from "../../hooks/useToast";
import { fromLocalInput, toLocalInput } from "../../lib/format";
import * as v from "../../lib/validation";

type Errors = Record<string, v.FieldError | string | null | undefined>;

/** A server validation error becomes a field error; anything else a form-level message. */
function serverErrors(err: unknown): Errors {
  if (err instanceof ApiError) return { [err.field ?? "_form"]: err.message };
  return { _form: String(err) };
}

const noErrors = (e: Errors) => Object.values(e).every((x) => !x);

function FormError({ error }: { error: Errors["_form"] }) {
  const msg = useFieldMessage();
  return error ? (
    <p role="alert" className="text-sm font-medium text-danger">
      {msg(error)}
    </p>
  ) : null;
}

interface EventDialogProps {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  event?: EventDetail;
  onSaved?: (e: EventDetail) => void;
}

/** Create or edit an event. Format checks run live; the backend re-checks everything. */
export function EventDialog(props: EventDialogProps) {
  const { t } = useTranslation();
  return (
    <Dialog
      open={props.open}
      onOpenChange={props.onOpenChange}
      title={props.event ? t("org.editEvent") : t("org.newEvent")}
    >
      <EventFormBody {...props} />
    </Dialog>
  );
}

/** The event form; Radix mounts it only while the dialog is open, so it starts fresh. */
function EventFormBody({ open, onOpenChange, event, onSaved }: EventDialogProps) {
  void open;
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const toast = useToast();
  const orgs = useQuery({ queryKey: ["orgs"], queryFn: () => api.list_orgs(), enabled: open });
  const [form, setForm] = useState(() => ({
    title: event?.title ?? "",
    org_name: event?.org_name ?? "",
    starts_on: event?.starts_on ?? "",
    ends_on: event?.ends_on ?? "",
    location_text: event?.location_text ?? "",
    description: event?.description ?? "",
  }));
  const [errors, setErrors] = useState<Errors>({});
  const check = (f = form): Errors => ({
    title: v.validate(f.title, v.required, v.maxLength(160)),
    org_name: v.validate(f.org_name, v.required, v.maxLength(120)),
    starts_on: v.validate(f.starts_on, v.dateValue),
    ends_on: v.validate(f.ends_on, v.dateValue) ?? v.dateRange(f.starts_on, f.ends_on),
    location_text: v.validate(f.location_text, v.maxLength(240)),
  });
  const save = useMutation({
    mutationFn: () => api.save_event({ ...form, id: event?.id }),
    onSuccess: (saved) => {
      toast({ tone: "ok", title: t("org.eventSaved") });
      void qc.invalidateQueries({ queryKey: ["events"] });
      qc.setQueryData(["event", saved.id], saved);
      onOpenChange(false);
      onSaved?.(saved);
    },
    onError: (err) => setErrors(serverErrors(err)),
  });
  const update = (key: keyof typeof form, value: string) => {
    const next = { ...form, [key]: value };
    setForm(next);
    if (errors[key]) setErrors({ ...errors, [key]: check(next)[key] ?? null });
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found = check();
    setErrors(found);
    if (noErrors(found)) save.mutate();
  };
  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <TextField
        label={t("org.eventName")}
        value={form.title}
        onChange={(e) => update("title", e.target.value)}
        error={msg(errors.title)}
        required
      />
      <TextField
        label={t("org.orgName")}
        value={form.org_name}
        list="org-choices"
        onChange={(e) => update("org_name", e.target.value)}
        error={msg(errors.org_name)}
        required
      />
      <datalist id="org-choices">
        {orgs.data?.map((o) => (
          <option key={o.id} value={o.name} />
        ))}
      </datalist>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("org.startDate")}
          type="date"
          value={form.starts_on}
          onChange={(e) => update("starts_on", e.target.value)}
          error={msg(errors.starts_on)}
          required
        />
        <TextField
          label={t("org.endDate")}
          type="date"
          value={form.ends_on}
          onChange={(e) => update("ends_on", e.target.value)}
          error={msg(errors.ends_on)}
          required
        />
      </div>
      <TextField
        label={t("org.location")}
        value={form.location_text}
        onChange={(e) => update("location_text", e.target.value)}
        error={msg(errors.location_text)}
      />
      <TextField
        label={t("org.description")}
        value={form.description}
        onChange={(e) => update("description", e.target.value)}
      />
      <FormError error={errors._form} />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={() => onOpenChange(false)}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={save.isPending}>
          {t("common.save")}
        </Button>
      </div>
    </form>
  );
}

interface ShiftDialogProps {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  eventId: number;
  shift?: EventShift;
}

/** Add or edit a shift. Capacity can't go below the people already signed up (backend rule). */
export function ShiftDialog(props: ShiftDialogProps) {
  const { t } = useTranslation();
  return (
    <Dialog
      open={props.open}
      onOpenChange={props.onOpenChange}
      title={props.shift ? t("org.editShift") : t("org.addShift")}
    >
      <ShiftFormBody {...props} />
    </Dialog>
  );
}

function ShiftFormBody({ onOpenChange, eventId, shift }: ShiftDialogProps) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState(() => ({
    role: shift?.role ?? "",
    starts_at: shift ? toLocalInput(shift.starts_at) : "",
    ends_at: shift ? toLocalInput(shift.ends_at) : "",
    capacity: String(shift?.capacity ?? ""),
    min_age: shift?.min_age == null ? "" : String(shift.min_age),
  }));
  const [errors, setErrors] = useState<Errors>({});
  const check = (f = form): Errors => ({
    role: v.validate(f.role, v.required, v.maxLength(160)),
    starts_at: v.validate(f.starts_at, v.dateValue),
    ends_at: v.validate(f.ends_at, v.dateValue) ?? v.shiftTimes(f.starts_at, f.ends_at),
    capacity: v.validate(f.capacity, v.capacity),
    min_age: v.validate(f.min_age, v.minAge),
  });
  const save = useMutation({
    mutationFn: () =>
      api.save_shift({
        id: shift?.id,
        event_id: eventId,
        role: form.role,
        starts_at: fromLocalInput(form.starts_at),
        ends_at: fromLocalInput(form.ends_at),
        capacity: form.capacity,
        min_age: form.min_age || null,
      }),
    onSuccess: (saved) => {
      toast({ tone: "ok", title: t("org.shiftSaved") });
      qc.setQueryData(["event", saved.id], saved);
      ["events", "orgDashboard"].forEach((k) => void qc.invalidateQueries({ queryKey: [k] }));
      onOpenChange(false);
    },
    onError: (err) => setErrors(serverErrors(err)),
  });
  const update = (key: keyof typeof form, value: string) => {
    const next = { ...form, [key]: value };
    setForm(next);
    if (errors[key]) setErrors({ ...errors, [key]: check(next)[key] ?? null });
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found = check();
    setErrors(found);
    if (noErrors(found)) save.mutate();
  };
  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <TextField
        label={t("org.role")}
        value={form.role}
        onChange={(e) => update("role", e.target.value)}
        error={msg(errors.role)}
        required
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("org.start")}
          type="datetime-local"
          value={form.starts_at}
          onChange={(e) => update("starts_at", e.target.value)}
          error={msg(errors.starts_at)}
          required
        />
        <TextField
          label={t("org.end")}
          type="datetime-local"
          value={form.ends_at}
          onChange={(e) => update("ends_at", e.target.value)}
          error={msg(errors.ends_at)}
          required
        />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("org.capacity")}
          type="number"
          min={1}
          max={500}
          value={form.capacity}
          onChange={(e) => update("capacity", e.target.value)}
          error={msg(errors.capacity)}
          required
        />
        <TextField
          label={t("org.minAge")}
          type="number"
          min={0}
          max={99}
          value={form.min_age}
          onChange={(e) => update("min_age", e.target.value)}
          error={msg(errors.min_age)}
        />
      </div>
      <FormError error={errors._form} />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={() => onOpenChange(false)}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={save.isPending}>
          {t("common.save")}
        </Button>
      </div>
    </form>
  );
}

/** Copy an event a number of days later. */
export function DuplicateDialog({
  open,
  onOpenChange,
  eventId,
  onDone,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  eventId: number;
  onDone: (e: EventDetail) => void;
}) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const toast = useToast();
  const [days, setDays] = useState("7");
  const [error, setError] = useState<v.FieldError | string | null>(null);
  const copy = useMutation({
    mutationFn: () => api.duplicate_event(eventId, Number(days)),
    onSuccess: (saved) => {
      toast({ tone: "ok", title: t("org.duplicated") });
      void qc.invalidateQueries({ queryKey: ["events"] });
      onOpenChange(false);
      onDone(saved);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : String(err)),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const n = Number(days);
    const bad = !Number.isInteger(n) || n < 1 || n > 365 ? { code: "NUMBER_FORMAT" } : null;
    setError(bad);
    if (!bad) copy.mutate();
  };
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("org.duplicateTitle")}
      description={t("org.duplicateHelp")}
    >
      <form onSubmit={submit} noValidate className="space-y-4">
        <TextField
          label={t("org.duplicateDays")}
          type="number"
          min={1}
          max={365}
          value={days}
          onChange={(e) => setDays(e.target.value)}
          error={msg(error)}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={copy.isPending}>
            {t("org.duplicate")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
