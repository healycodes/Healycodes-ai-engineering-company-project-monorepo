"use client";

import { useRef, useState, type DragEvent } from "react";
import { Card } from "@/components/ui/Card";
import { analyzeIncidents, downloadResults, type IncidentSummary } from "@/lib/incidents";

type State =
  | { kind: "idle" }
  | { kind: "loading"; fileName: string }
  | { kind: "error"; message: string }
  | { kind: "done"; summary: IncidentSummary };


export function IncidentAnalyzer() {
  const [state, setState] = useState<State>({ kind: "idle" });
  const [dragging, setDragging] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  async function handleFile(file: File | undefined) {
    if (!file) return;
    setExportError(null);
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setState({ kind: "error", message: "Only .csv files are accepted." });
      return;
    }
    setState({ kind: "loading", fileName: file.name });
    try {
      setState({ kind: "done", summary: await analyzeIncidents(file) });
    } catch (error) {
      setState({ kind: "error", message: (error as Error).message });
    } finally {
      if (input.current) input.current.value = "";
    }
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    handleFile(event.dataTransfer.files[0]);
  }

  async function onExport() {
    setExportError(null);
    setExporting(true);
    try {
      await downloadResults();
    } catch (error) {
      setExportError((error as Error).message);
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className="space-y-6">
      <label
        htmlFor="incident-file"
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
          dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300 bg-white hover:border-indigo-400"
        }`}
      >
        <span className="text-sm font-medium text-slate-900">
          {state.kind === "loading" ? `Analysing ${state.fileName}…` : "Drop the ticket CSV here or click to choose a file"}
        </span>
        <span className="mt-1 text-xs text-slate-500">
          Columns: ticket_id, date, client_company, category, description, agent_id, status, customer_email, satisfaction_score
        </span>
        <input
          ref={input}
          id="incident-file"
          type="file"
          accept=".csv,text/csv"
          className="sr-only"
          disabled={state.kind === "loading"}
          onChange={(event) => handleFile(event.target.files?.[0])}
        />
      </label>

      {state.kind === "error" && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {state.message}
        </p>
      )}

      {state.kind === "done" && (
        <Summary summary={state.summary} onExport={onExport} exporting={exporting} exportError={exportError} />
      )}
    </div>
  );
}

function Summary({
  summary,
  onExport,
  exporting,
  exportError,
}: {
  summary: IncidentSummary;
  onExport: () => void;
  exporting: boolean;
  exportError: string | null;
}) {
  const { totals, satisfaction } = summary;
  const maxScore = Math.max(1, ...satisfaction.distribution.map((d) => d.count));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Results for <span className="font-medium text-slate-900">{summary.source_file}</span>
        </p>
        <button
          type="button"
          onClick={onExport}
          disabled={exporting}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500 disabled:opacity-60"
        >
          {exporting ? "Preparing…" : "Download results CSV"}
        </button>
      </div>
      {exportError && (
        <p role="alert" className="text-sm text-rose-600">
          {exportError}
        </p>
      )}

      {totals.invalid_records > 0 ? (
        <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm text-amber-900">
          <p className="font-semibold">
            {totals.invalid_records} of {totals.total_records} records are invalid or incomplete and were left out of the metrics.
          </p>
          <ul className="mt-2 space-y-1">
            {summary.invalid_by_rule.map((rule) => (
              <li key={rule.rule}>
                <span className="tabular-nums font-medium">{rule.count}</span> × {rule.label}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-amber-800">
            Tickets to fix: {summary.invalid_details.map((d) => `${d.ticket_id} (row ${d.row})`).join(", ")}
          </p>
        </div>
      ) : (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-4 text-sm text-emerald-800">
          All {totals.total_records} records passed validation.
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Total records" value={totals.total_records} />
        <Stat label="Valid" value={totals.valid_records} />
        <Stat label="Invalid / incomplete" value={totals.invalid_records} />
        <Stat
          label="Avg. satisfaction"
          value={satisfaction.average === null ? "n/a" : satisfaction.average.toFixed(2)}
          detail={`out of 5 · ${satisfaction.scored_tickets} of ${satisfaction.closed_tickets} closed tickets scored`}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="By category (valid records)">
          <Breakdown rows={summary.by_category.map((c) => ({ label: c.category, count: c.count, percent: c.percent }))} />
        </Card>
        <Card title="By status (valid records)">
          <Breakdown rows={summary.by_status.map((s) => ({ label: s.status, count: s.count, percent: s.percent }))} />
        </Card>
        <Card title="Satisfaction (closed tickets)">
          <ul className="space-y-2.5">
            {satisfaction.distribution.map((d) => (
              <li key={d.score} className="grid grid-cols-[8.5rem_1fr_2rem] items-center gap-3 text-sm">
                <span className="truncate text-slate-600">
                  {d.score} · {d.label}
                </span>
                <span className="h-2.5 rounded-full bg-slate-100">
                  <span className="block h-2.5 rounded-full bg-indigo-500" style={{ width: `${(d.count / maxScore) * 100}%` }} />
                </span>
                <span className="text-right tabular-nums font-medium text-slate-900">{d.count}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}

function Stat({ label, value, detail }: { label: string; value: number | string; detail?: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-semibold tabular-nums text-slate-900">{value}</p>
      {detail && <p className="mt-1 text-xs text-slate-500">{detail}</p>}
    </div>
  );
}

function Breakdown({ rows }: { rows: { label: string; count: number; percent: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <ul className="space-y-2.5">
      {rows.map((row) => (
        <li key={row.label} className="grid grid-cols-[6.5rem_1fr_4.5rem] items-center gap-3 text-sm">
          <span className="truncate font-mono text-xs text-slate-600">{row.label}</span>
          <span className="h-2.5 rounded-full bg-slate-100">
            <span className="block h-2.5 rounded-full bg-indigo-500" style={{ width: `${(row.count / max) * 100}%` }} />
          </span>
          <span className="text-right tabular-nums text-slate-900">
            <span className="font-medium">{row.count}</span> <span className="text-xs text-slate-500">{row.percent.toFixed(1)}%</span>
          </span>
        </li>
      ))}
    </ul>
  );
}
