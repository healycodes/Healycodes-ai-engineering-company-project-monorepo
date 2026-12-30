"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Card } from "@/components/ui/Card";
import {
  CATEGORIES,
  COUNTRIES,
  CURRENCY_BY_COUNTRY,
  categoryLabel,
  createSupplier,
  daysUntil,
  listSuppliers,
  updateRate,
  updateStatus,
  type Category,
  type Country,
  type Supplier,
} from "@/lib/suppliers";
import { percentChange, track } from "@/lib/telemetry";
import { useFormTelemetry } from "@/components/telemetry/useFormTelemetry";

const RENEWAL_WINDOW_DAYS = 60;

const money = (value: number, currency: string) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency, maximumFractionDigits: 2 }).format(value);

export function SupplierDirectory() {
  const [country, setCountry] = useState("");
  const [category, setCategory] = useState("");
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [reloadKey, setReloadKey] = useState(0);

  // Refetch whenever a filter changes (no page reload). State is only set in the promise callbacks.
  useEffect(() => {
    let cancelled = false;
    listSuppliers({ country, category })
      .then((data) => {
        if (cancelled) return;
        setSuppliers(data);
        setError(null);
      })
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [country, category, reloadKey]);

  const applyFilter = (set: (v: string) => void) => (value: string) => {
    setLoading(true);
    set(value);
  };

  const replace = (updated: Supplier) => setSuppliers((list) => list.map((s) => (s.id === updated.id ? updated : s)));

  const active = suppliers.filter((s) => s.status === "active").length;
  const renewing = suppliers.filter((s) => {
    const d = daysUntil(s.contract_renewal_date);
    return d !== null && d >= 0 && d <= RENEWAL_WINDOW_DAYS;
  }).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <Filter label="Country" value={country} onChange={applyFilter(setCountry)} options={COUNTRIES.map((c) => [c, c])} />
        <Filter
          label="Category"
          value={category}
          onChange={applyFilter(setCategory)}
          options={CATEGORIES.map((c) => [c, categoryLabel(c)])}
        />
        {(country || category) && (
          <button
            type="button"
            onClick={() => {
              setLoading(true);
              setCountry("");
              setCategory("");
            }}
            className="text-sm text-indigo-600 hover:underline"
          >
            Clear filters
          </button>
        )}
        <p className="ml-auto text-sm text-slate-500" aria-live="polite">
          {loading ? "Loading…" : `${suppliers.length} suppliers · ${active} active · ${suppliers.length - active} suspended`}
          {renewing > 0 && <span className="ml-2 font-medium text-amber-700">· {renewing} renewing within 60 days</span>}
        </p>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </p>
      )}

      <div className="grid gap-6 xl:grid-cols-[1fr_22rem]">
        <section className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Supplier</th>
                <th className="px-4 py-3">Country</th>
                <th className="px-4 py-3">Categories</th>
                <th className="px-4 py-3 text-right">Monthly rate</th>
                <th className="px-4 py-3">Renewal</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {!loading && suppliers.length === 0 && !error && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No suppliers match these filters.
                  </td>
                </tr>
              )}
              {suppliers.map((s) => (
                <SupplierRow
                  key={s.id}
                  supplier={s}
                  onUpdated={(updated, message) => {
                    replace(updated);
                    setNotice(message);
                    setError(null);
                  }}
                  onError={(message) => {
                    setError(message);
                    setNotice(null);
                  }}
                />
              ))}
            </tbody>
          </table>
        </section>

        <NewSupplierForm
          onCreated={(created) => {
            setNotice(`${created.name} was added to the directory (id ${created.id}).`);
            setError(null);
            setReloadKey((k) => k + 1);
          }}
        />
      </div>
    </div>
  );
}

function Filter({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: [string, string][];
}) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-w-48 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
      >
        <option value="">All</option>
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

function SupplierRow({
  supplier: s,
  onUpdated,
  onError,
}: {
  supplier: Supplier;
  onUpdated: (s: Supplier, message: string) => void;
  onError: (message: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [rate, setRate] = useState(String(s.monthly_rate));
  const [busy, setBusy] = useState(false);
  const suspended = s.status === "suspended";
  const days = daysUntil(s.contract_renewal_date);
  const renewingSoon = days !== null && days >= 0 && days <= RENEWAL_WINDOW_DAYS;

  async function saveRate(event: FormEvent) {
    event.preventDefault();
    const value = Number(rate);
    if (!Number.isFinite(value) || value <= 0) {
      onError("The monthly rate must be a number greater than 0.");
      return;
    }
    setBusy(true);
    try {
      const updated = await updateRate(s.id, value);
      track("supplier_rate_changed", { supplier_id: s.id, change_pct: percentChange(s.monthly_rate, value) });
      setEditing(false);
      onUpdated(updated, `${s.name}: rate updated to ${money(updated.monthly_rate, updated.currency)}.`);
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function toggleStatus() {
    setBusy(true);
    try {
      const updated = await updateStatus(s.id, suspended ? "active" : "suspended");
      track("supplier_status_changed", { supplier_id: s.id, new_status: updated.status });
      onUpdated(updated, `${s.name} is now ${updated.status}.`);
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <tr className={`${suspended ? "bg-slate-50 text-slate-500" : ""} ${renewingSoon ? "bg-amber-50/60" : ""}`}>
      <td className="px-4 py-3 align-top">
        <p className={`font-medium ${suspended ? "text-slate-500 line-through decoration-slate-300" : "text-slate-900"}`}>
          {s.name}
        </p>
        {s.notes && <p className="mt-0.5 max-w-xs text-xs text-slate-500">{s.notes}</p>}
      </td>
      <td className="px-4 py-3 align-top whitespace-nowrap">{s.country}</td>
      <td className="px-4 py-3 align-top">
        <div className="flex flex-wrap gap-1">
          {s.categories.map((c) => (
            <span key={c} className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">
              {categoryLabel(c)}
            </span>
          ))}
        </div>
      </td>
      <td className="px-4 py-3 align-top text-right whitespace-nowrap">
        {editing ? (
          <form onSubmit={saveRate} className="flex items-center justify-end gap-1">
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={rate}
              onChange={(e) => setRate(e.target.value)}
              aria-label={`New monthly rate for ${s.name}`}
              className="w-24 rounded border border-slate-300 px-2 py-1 text-right text-sm"
              autoFocus
            />
            <button disabled={busy} className="rounded bg-indigo-600 px-2 py-1 text-xs text-white disabled:opacity-60">
              Save
            </button>
            <button
              type="button"
              onClick={() => {
                setEditing(false);
                setRate(String(s.monthly_rate));
              }}
              className="px-1 text-xs text-slate-500"
            >
              Cancel
            </button>
          </form>
        ) : (
          <>
            <button
              type="button"
              onClick={() => setEditing(true)}
              className="font-medium tabular-nums text-slate-900 hover:text-indigo-600"
              title="Edit monthly rate"
            >
              {money(s.monthly_rate, s.currency)} <span className="text-xs text-slate-400">✎</span>
            </button>
            <p className="text-[11px] text-slate-400">updated {new Date(s.updated_at).toLocaleDateString("en-GB")}</p>
          </>
        )}
      </td>
      <td className="px-4 py-3 align-top whitespace-nowrap text-xs">
        {s.contract_renewal_date ? (
          <>
            <span className={renewingSoon ? "font-semibold text-amber-800" : ""}>{s.contract_renewal_date}</span>
            {renewingSoon && <p className="text-amber-700">in {days} days</p>}
            {days !== null && days < 0 && <p className="text-slate-400">date passed</p>}
          </>
        ) : (
          <span className="text-slate-400">—</span>
        )}
      </td>
      <td className="px-4 py-3 align-top">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${
              suspended ? "bg-rose-50 text-rose-700 ring-rose-600/20" : "bg-emerald-50 text-emerald-700 ring-emerald-600/20"
            }`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${suspended ? "bg-rose-500" : "bg-emerald-500"}`} />
            {s.status}
          </span>
          <button
            type="button"
            onClick={toggleStatus}
            disabled={busy}
            className="rounded border border-slate-300 px-2 py-0.5 text-xs text-slate-700 hover:bg-slate-100 disabled:opacity-60"
          >
            {suspended ? "Activate" : "Suspend"}
          </button>
        </div>
      </td>
    </tr>
  );
}

const EMPTY = {
  name: "",
  country: "Spain" as Country,
  categories: [] as Category[],
  monthly_rate: "",
  status: "active" as "active" | "suspended",
  contract_renewal_date: "",
  contact_email: "",
  notes: "",
};

function NewSupplierForm({ onCreated }: { onCreated: (s: Supplier) => void }) {
  const [form, setForm] = useState(EMPTY);
  const [errors, setErrors] = useState<string[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const currency = CURRENCY_BY_COUNTRY[form.country];
  const telemetry = useFormTelemetry("supplier");

  function change(part: Partial<typeof EMPTY>) {
    const next = { ...form, ...part };
    setForm(next);
    telemetry.changed([next.name, next.categories.length, next.monthly_rate, next.contract_renewal_date, next.contact_email, next.notes].filter(Boolean).length);
  }

  /** Field → message. */
  function validate(): Record<string, string> {
    const problems: Record<string, string> = {};
    if (!form.name.trim()) problems.name = "Name is required.";
    if (form.categories.length === 0) problems.categories = "Pick at least one category.";
    const rate = Number(form.monthly_rate);
    if (!form.monthly_rate || !Number.isFinite(rate) || rate <= 0) problems.monthly_rate = "Monthly rate must be greater than 0.";
    if (form.contact_email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.contact_email))
      problems.contact_email = "Contact email is not valid.";
    return problems;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setApiError(null);
    const problems = validate();
    setErrors(Object.values(problems));
    if (Object.keys(problems).length) {
      telemetry.failed(Object.keys(problems), "browser");
      return;
    }
    setSaving(true);
    try {
      const created = await createSupplier({
        name: form.name.trim(),
        country: form.country,
        categories: form.categories,
        monthly_rate: Number(form.monthly_rate),
        currency,
        status: form.status,
        ...(form.contract_renewal_date && { contract_renewal_date: form.contract_renewal_date }),
        ...(form.contact_email && { contact_email: form.contact_email.trim() }),
        ...(form.notes.trim() && { notes: form.notes.trim() }),
      });
      telemetry.saved();
      setForm(EMPTY);
      onCreated(created);
    } catch (e) {
      setApiError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  const toggleCategory = (c: Category) =>
    change({ categories: form.categories.includes(c) ? form.categories.filter((x) => x !== c) : [...form.categories, c] });

  const input = "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

  return (
    <Card title="Register a supplier" className="self-start">
      <form onSubmit={submit} noValidate className="space-y-3 text-sm">
        <label className="block">
          <span className="text-xs font-medium text-slate-600">Name *</span>
          <input className={input} value={form.name} onChange={(e) => change({ name: e.target.value })} />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Country *</span>
            <select
              className={input}
              value={form.country}
              onChange={(e) => change({ country: e.target.value as Country })}
            >
              {COUNTRIES.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Monthly rate ({currency}) *</span>
            <input
              className={input}
              type="number"
              min="0.01"
              step="0.01"
              value={form.monthly_rate}
              onChange={(e) => change({ monthly_rate: e.target.value })}
            />
          </label>
        </div>
        <fieldset>
          <legend className="text-xs font-medium text-slate-600">Categories *</legend>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {CATEGORIES.map((c) => {
              const on = form.categories.includes(c);
              return (
                <button
                  key={c}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggleCategory(c)}
                  className={`rounded-full border px-2 py-0.5 text-xs ${
                    on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-300 text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {categoryLabel(c)}
                </button>
              );
            })}
          </div>
        </fieldset>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Status</span>
            <select
              className={input}
              value={form.status}
              onChange={(e) => change({ status: e.target.value as "active" | "suspended" })}
            >
              <option value="active">active</option>
              <option value="suspended">suspended</option>
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Renewal date</span>
            <input
              className={input}
              type="date"
              value={form.contract_renewal_date}
              onChange={(e) => change({ contract_renewal_date: e.target.value })}
            />
          </label>
        </div>
        <label className="block">
          <span className="text-xs font-medium text-slate-600">Contact email</span>
          <input
            className={input}
            type="email"
            value={form.contact_email}
            onChange={(e) => change({ contact_email: e.target.value })}
          />
        </label>
        <label className="block">
          <span className="text-xs font-medium text-slate-600">Notes</span>
          <textarea
            className={input}
            rows={2}
            value={form.notes}
            onChange={(e) => change({ notes: e.target.value })}
          />
        </label>

        {errors.length > 0 && (
          <ul role="alert" className="list-disc space-y-0.5 pl-5 text-xs text-rose-600">
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        )}
        {apiError && (
          <p role="alert" className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            The API rejected the supplier: {apiError}
          </p>
        )}
        <button
          disabled={saving}
          className="w-full rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-500 disabled:opacity-60"
        >
          {saving ? "Saving…" : "Add supplier"}
        </button>
      </form>
    </Card>
  );
}
