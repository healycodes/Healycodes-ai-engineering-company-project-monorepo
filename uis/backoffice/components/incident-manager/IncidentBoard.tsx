"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { track } from "@/lib/telemetry";
import {
  BRANCHES,
  BRANCH_LABELS,
  CATEGORY_LABELS,
  NEXT_STATUSES,
  ORIGINS,
  ORIGIN_LABELS,
  STATUSES,
  STATUS_LABELS,
  changeStatus,
  getSummary,
  listIncidents,
  type Filters,
  type Incident,
  type Status,
  type Summary,
} from "@/lib/incidentManager";

const STATUS_TONE: Record<Status, "green" | "blue" | "slate" | "red"> = {
  open: "red",
  in_progress: "blue",
  resolved: "green",
  discarded: "slate",
};

const select =
  "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200";

const hoursBetween = (from: string, to: string) =>
  Math.max(0, Math.round((Date.parse(to) - Date.parse(from)) / 36_000) / 100);

function friendly(err: unknown): string {
  const e = err as { status?: number; message?: string };
  if (e?.status === 0) return "We couldn't reach the server. Check your connection.";
  if ((e?.status ?? 500) >= 500) return "The server had a problem loading this.";
  return e?.message ?? "Something went wrong.";
}

export function IncidentBoard() {
  const [filters, setFilters] = useState<Filters>({ status: "", origin: "", branch: "" });
  const [items, setItems] = useState<Incident[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [rowState, setRowState] = useState<Record<number, { busy?: boolean; error?: string }>>({});

  const loadList = useCallback(async (f: Filters) => {
    setLoading(true);
    setError(null);
    try {
      setItems(await listIncidents(f));
    } catch (err) {
      setError(friendly(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadSummary = useCallback(async () => {
    setSummaryError(null);
    try {
      setSummary(await getSummary());
    } catch (err) {
      setSummaryError(friendly(err));
    }
  }, []);

  useEffect(() => {
    loadList(filters);
  }, [filters, loadList]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  async function move(incident: Incident, next: Status) {
    const previous = incident;
    // show the change at once, undo it if the server says no
    setItems((list) => list?.map((i) => (i.id === incident.id ? { ...i, status: next } : i)) ?? null);
    setRowState((s) => ({ ...s, [incident.id]: { busy: true } }));
    try {
      const saved = await changeStatus(incident.id, next);
      track("incident_status_changed", {
        incident_id: saved.id,
        from_status: previous.status,
        to_status: saved.status,
        category: saved.category,
        branch: saved.branch,
        hours_in_previous_status: hoursBetween(previous.updated_at, saved.updated_at),
      });
      setItems((list) => {
        const updated = list?.map((i) => (i.id === saved.id ? saved : i)) ?? null;
        // drop it if it no longer matches the status filter
        return filters.status ? updated?.filter((i) => i.status === filters.status) ?? null : updated;
      });
      setRowState((s) => ({ ...s, [incident.id]: {} }));
      loadSummary();
    } catch (err) {
      setItems((list) => list?.map((i) => (i.id === previous.id ? previous : i)) ?? null);
      setRowState((s) => ({
        ...s,
        [incident.id]: { error: `Couldn't change the status: ${friendly(err)} It is back to ${STATUS_LABELS[previous.status]}.` },
      }));
    }
  }

  const filtered = !!(filters.status || filters.origin || filters.branch);

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_20rem]">
      <div className="space-y-4">
        <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <FilterSelect label="Status" value={filters.status ?? ""} onChange={(v) => setFilters((f) => ({ ...f, status: v as Status | "" }))}
            options={STATUSES.map((s) => [s, STATUS_LABELS[s]])} />
          <FilterSelect label="Origin" value={filters.origin ?? ""} onChange={(v) => setFilters((f) => ({ ...f, origin: v as Filters["origin"] }))}
            options={ORIGINS.map((o) => [o, ORIGIN_LABELS[o]])} />
          <FilterSelect label="Branch" value={filters.branch ?? ""} onChange={(v) => setFilters((f) => ({ ...f, branch: v as Filters["branch"] }))}
            options={BRANCHES.map((b) => [b, BRANCH_LABELS[b]])} />
          {filtered && (
            <button type="button" onClick={() => setFilters({ status: "", origin: "", branch: "" })}
              className="mb-0.5 rounded-lg px-3 py-2 text-sm text-slate-600 hover:bg-slate-100">Clear filters</button>
          )}
        </div>

        {loading && !items && (
          <div className="space-y-2" aria-busy="true" aria-label="Loading incidents">
            {[0, 1, 2, 3].map((i) => <div key={i} className="h-20 animate-pulse rounded-xl bg-slate-100" />)}
          </div>
        )}

        {error && (
          <div role="alert" className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            <span>Couldn&apos;t load incidents. {error}</span>
            <button type="button" onClick={() => loadList(filters)} className="rounded-lg bg-white px-3 py-1.5 font-medium text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100">Retry</button>
          </div>
        )}

        {!error && items && items.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
            <p className="font-medium text-slate-900">{filtered ? "No incidents match these filters." : "No incidents yet."}</p>
            <p className="mt-1 text-sm text-slate-500">
              {filtered ? "Try another status, origin or branch." : "Register the first one, or load the history with the seed script."}
            </p>
            <Link href="/incident-manager/new" className="mt-4 inline-block rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">Register incident</Link>
          </div>
        )}

        {!error && items && items.length > 0 && (
          <>
            <p className="text-xs text-slate-500">{items.length} incident{items.length === 1 ? "" : "s"}{loading ? " · refreshing…" : ""}</p>
            <ul className="space-y-2">
              {items.map((i) => {
                const state = rowState[i.id] ?? {};
                const next = NEXT_STATUSES[i.status];
                return (
                  <li key={i.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <p className="flex items-center gap-2 text-xs text-slate-500">
                          <span className="font-mono">#{i.id}</span>
                          <span>{new Date(i.created_at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}</span>
                        </p>
                        <p className="mt-0.5 font-medium text-slate-900">{i.title}</p>
                        <p className="mt-1 line-clamp-2 text-sm text-slate-600">{i.description}</p>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          <Badge tone="indigo">{CATEGORY_LABELS[i.category]}</Badge>
                          <Badge tone="slate">{ORIGIN_LABELS[i.origin]}</Badge>
                          <Badge tone="slate">{BRANCH_LABELS[i.branch]}</Badge>
                        </div>
                      </div>
                      <div className="flex flex-col items-end gap-2">
                        <Badge tone={STATUS_TONE[i.status]}>{STATUS_LABELS[i.status]}</Badge>
                        {next.length > 0 ? (
                          <label className="text-xs text-slate-500">
                            <span className="sr-only">Change status of incident {i.id}</span>
                            <select
                              value=""
                              disabled={state.busy}
                              onChange={(e) => e.target.value && move(i, e.target.value as Status)}
                              className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs disabled:opacity-60"
                            >
                              <option value="">{state.busy ? "Saving…" : "Move to…"}</option>
                              {next.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
                            </select>
                          </label>
                        ) : (
                          <span className="text-xs text-slate-400">Final</span>
                        )}
                      </div>
                    </div>
                    {state.error && <p role="alert" className="mt-2 text-xs text-rose-600">{state.error}</p>}
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </div>

      <SummaryPanel summary={summary} error={summaryError} onRetry={loadSummary} />
    </div>
  );
}

function FilterSelect({ label, value, onChange, options }: {
  label: string; value: string; onChange: (v: string) => void; options: [string, string][];
}) {
  return (
    <label className="min-w-[10rem] flex-1 text-xs font-medium text-slate-600">
      {label}
      <select aria-label={`Filter by ${label.toLowerCase()}`} value={value} onChange={(e) => onChange(e.target.value)} className={select}>
        <option value="">All</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  );
}

function SummaryPanel({ summary, error, onRetry }: { summary: Summary | null; error: string | null; onRetry: () => void }) {
  return (
    <aside className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:sticky xl:top-6 xl:self-start" aria-label="Summary">
      <h2 className="text-sm font-semibold text-slate-900">Summary</h2>
      {error ? (
        <div className="text-sm text-slate-600">
          <p>The summary isn&apos;t available right now. The list still works.</p>
          <button type="button" onClick={onRetry} className="mt-2 text-sm font-medium text-indigo-600 hover:underline">Try again</button>
        </div>
      ) : !summary ? (
        <div className="h-40 animate-pulse rounded-lg bg-slate-100" aria-busy="true" />
      ) : (
        <>
          <p className="text-3xl font-semibold text-slate-900">{summary.total}<span className="ml-1 text-sm font-normal text-slate-500">incidents</span></p>
          <Group title="By status" data={summary.by_status} labels={STATUS_LABELS} total={summary.total} />
          <Group title="By category" data={summary.by_category} labels={CATEGORY_LABELS} total={summary.total} hideZero />
          <Group title="By origin" data={summary.by_origin} labels={ORIGIN_LABELS} total={summary.total} />
          <Group title="By branch" data={summary.by_branch} labels={BRANCH_LABELS} total={summary.total} />
        </>
      )}
    </aside>
  );
}

function Group<K extends string>({ title, data, labels, total, hideZero }: {
  title: string; data: Record<K, number>; labels: Record<K, string>; total: number; hideZero?: boolean;
}) {
  const rows = (Object.keys(labels) as K[]).filter((k) => !hideZero || data[k]);
  return (
    <div>
      <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-xs text-slate-400">None yet</p>
      ) : (
        <ul className="space-y-1.5">
          {rows.map((k) => (
            <li key={k} className="text-xs">
              <div className="flex justify-between text-slate-700"><span>{labels[k]}</span><span className="tabular-nums">{data[k] ?? 0}</span></div>
              <div className="mt-0.5 h-1.5 rounded-full bg-slate-100">
                <div className="h-1.5 rounded-full bg-indigo-500" style={{ width: `${total ? ((data[k] ?? 0) / total) * 100 : 0}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
