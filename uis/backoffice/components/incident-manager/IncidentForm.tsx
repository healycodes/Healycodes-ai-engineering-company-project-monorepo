"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { useFormTelemetry } from "@/components/telemetry/useFormTelemetry";
import { ApiError } from "@/lib/auth";
import {
  BRANCHES,
  BRANCH_LABELS,
  CATEGORIES,
  CATEGORY_LABELS,
  ORIGINS,
  ORIGIN_LABELS,
  TITLE_MAX,
  createIncident,
  type Branch,
  type Category,
  type Incident,
  type Origin,
} from "@/lib/incidentManager";

interface FormState {
  title: string;
  description: string;
  category: Category | "";
  origin: Origin | "";
  branch: Branch | "";
}

const EMPTY: FormState = { title: "", description: "", category: "", origin: "", branch: "" };

const input =
  "mt-1 block w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900 shadow-sm focus:outline-none focus:ring-2";
const ok = "border-slate-300 focus:border-indigo-500 focus:ring-indigo-200";
const bad = "border-rose-400 focus:border-rose-500 focus:ring-rose-200";

/** Checks done in the browser before sending, with the same wording as the API. */
function check(f: FormState): Record<string, string> {
  const e: Record<string, string> = {};
  if (!f.title.trim()) e.title = "Title is required.";
  else if (f.title.trim().length > TITLE_MAX) e.title = `Title is too long (max ${TITLE_MAX} characters).`;
  if (!f.description.trim()) e.description = "Description is required.";
  if (!f.category) e.category = "Choose a category.";
  if (!f.origin) e.origin = "Choose where the incident came from.";
  if (!f.branch) e.branch = "Choose the office this incident belongs to.";
  return e;
}

export function IncidentForm() {
  const [form, setForm] = useState<FormState>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<Incident | null>(null);
  const telemetry = useFormTelemetry("incident");

  function set<K extends keyof FormState>(key: K, value: FormState[K]) {
    const next = { ...form, [key]: value };
    setForm(next);
    telemetry.changed(Object.values(next).filter(Boolean).length);
    setErrors((e) => {
      const rest = { ...e };
      delete rest[key];
      return rest;
    });
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setFormError(null);
    setCreated(null);
    const found = check(form);
    setErrors(found);
    if (Object.keys(found).length) {
      telemetry.failed(Object.keys(found), "browser");
      document.getElementById(`incident-${Object.keys(found)[0]}`)?.focus();
      return;
    }
    setBusy(true);
    try {
      const incident = await createIncident({
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category as Category,
        origin: form.origin as Origin,
        branch: form.branch as Branch,
      });
      telemetry.saved();
      setCreated(incident);
      setForm(EMPTY);
    } catch (err) {
      const apiErr = err as ApiError;
      if (apiErr.fields && Object.keys(apiErr.fields).length) {
        telemetry.failed(Object.keys(apiErr.fields), "api");
        setErrors(apiErr.fields);
      }
      setFormError(
        apiErr.status === 0 || apiErr.status >= 500
          ? "We couldn't save the incident. Check your connection and try again — nothing was lost."
          : apiErr.message,
      );
    } finally {
      setBusy(false);
    }
  }

  const branchMatters = form.origin === "branch";

  return (
    <form onSubmit={submit} noValidate className="max-w-2xl space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {created && (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          Incident #{created.id} “{created.title}” was registered as <strong>Open</strong>.{" "}
          <Link href="/incident-manager" className="font-medium underline">See all incidents</Link>
        </div>
      )}
      {formError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {formError}
        </div>
      )}

      <Field id="title" label="Title" error={errors.title} hint={`${form.title.trim().length}/${TITLE_MAX}`}>
        <input
          id="incident-title"
          value={form.title}
          maxLength={TITLE_MAX + 20}
          onChange={(e) => set("title", e.target.value)}
          placeholder="Short summary, e.g. ATS not syncing candidates"
          aria-invalid={!!errors.title}
          aria-describedby={errors.title ? "incident-title-error" : undefined}
          className={`${input} ${errors.title ? bad : ok}`}
        />
      </Field>

      <Field id="description" label="Description" error={errors.description}>
        <textarea
          id="incident-description"
          rows={4}
          value={form.description}
          onChange={(e) => set("description", e.target.value)}
          placeholder="What happened, who is affected, since when"
          aria-invalid={!!errors.description}
          aria-describedby={errors.description ? "incident-description-error" : undefined}
          className={`${input} ${errors.description ? bad : ok}`}
        />
      </Field>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="category" label="Category" error={errors.category}>
          <select
            id="incident-category"
            value={form.category}
            onChange={(e) => set("category", e.target.value as Category)}
            aria-invalid={!!errors.category}
            className={`${input} ${errors.category ? bad : ok}`}
          >
            <option value="">Choose a category…</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>
            ))}
          </select>
        </Field>

        <Field id="origin" label="Origin" error={errors.origin}>
          <select
            id="incident-origin"
            value={form.origin}
            onChange={(e) => set("origin", e.target.value as Origin)}
            aria-invalid={!!errors.origin}
            className={`${input} ${errors.origin ? bad : ok}`}
          >
            <option value="">Who reported it?</option>
            {ORIGINS.map((o) => (
              <option key={o} value={o}>{ORIGIN_LABELS[o]}</option>
            ))}
          </select>
        </Field>
      </div>

      <div className={branchMatters ? "rounded-lg bg-indigo-50 p-3 ring-1 ring-indigo-200" : ""}>
        <Field
          id="branch"
          label="Branch"
          error={errors.branch}
          hint={branchMatters ? "The office that reported it" : "Office the incident belongs to"}
        >
          <select
            id="incident-branch"
            value={form.branch}
            onChange={(e) => set("branch", e.target.value as Branch)}
            aria-invalid={!!errors.branch}
            className={`${input} ${errors.branch ? bad : branchMatters ? "border-indigo-400 focus:ring-indigo-200" : ok}`}
          >
            <option value="">Choose an office…</option>
            {BRANCHES.map((b) => (
              <option key={b} value={b}>{BRANCH_LABELS[b]}</option>
            ))}
          </select>
        </Field>
      </div>

      <div className="flex items-center gap-3 pt-2">
        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy && <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden />}
          {busy ? "Saving…" : "Register incident"}
        </button>
        <Link href="/incident-manager" className="text-sm text-slate-600 hover:text-slate-900">Cancel</Link>
      </div>
    </form>
  );
}

function Field({
  id,
  label,
  error,
  hint,
  children,
}: {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <label htmlFor={`incident-${id}`} className="text-sm font-medium text-slate-700">
          {label} <span className="text-rose-500">*</span>
        </label>
        {hint && <span className="text-xs text-slate-400">{hint}</span>}
      </div>
      {children}
      {error && (
        <p id={`incident-${id}-error`} className="mt-1 text-xs text-rose-600">{error}</p>
      )}
    </div>
  );
}
