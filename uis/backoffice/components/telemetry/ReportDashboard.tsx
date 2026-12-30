"use client";

import { useCallback, useState, type FormEvent, type ReactNode } from "react";
import { ErrorBox, inputClass, LoadingRows, useLoad } from "@/components/inventory/shared";
import { Card } from "@/components/ui/Card";
import { formatNumber } from "@/lib/format";
import {
  daysIn, daysProblem, getReport, milliseconds, percent, sumBy, type Days, type TelemetryReport,
} from "@/lib/telemetryReport";
import { DailyBars, dayLabel } from "./DailyBars";

const moment = (iso: string) => new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });

/** The first `names` columns are text. The rest are numbers, aligned to the right. */
function Table({ head, names, rows }: { head: string[]; names: number; rows: ReactNode[][] }) {
  const side = (i: number) => (i < names ? "text-left" : "text-right tabular-nums");
  return (
    <div className="max-h-80 overflow-auto rounded-lg border border-slate-200">
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-slate-50 text-xs text-slate-500">
          <tr>{head.map((name, i) => <th key={name} scope="col" className={`whitespace-nowrap px-3 py-2 font-medium ${side(i)}`}>{name}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-slate-700">
          {rows.map((row, r) => (
            <tr key={r}>{row.map((cell, i) => <td key={i} className={`whitespace-nowrap px-3 py-2 ${side(i)}`}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Metric({ title, question, empty, wide, children }: {
  title: string; question: string; empty: boolean; wide?: boolean; children: ReactNode;
}) {
  return (
    <Card title={title} className={`min-w-0 ${wide ? "xl:col-span-2" : ""}`}>
      <p className="-mt-2 mb-5 text-sm text-slate-500">{question}</p>
      {empty ? <p className="text-sm text-slate-500">No data in this period.</p> : <div className="space-y-5">{children}</div>}
    </Card>
  );
}

const code = (text: string) => <span className="font-mono text-xs">{text}</span>;

function Metrics({ report }: { report: TelemetryReport }) {
  const { events_per_day, error_rate_by_type, api_latency_per_day, auth_failure_rate } = report.metrics;
  const days = daysIn(report.period);

  const events = sumBy(events_per_day, (row) => row.date, (row) => row.count);
  const errors = sumBy(error_rate_by_type, (row) => row.date, (row) => row.errors);
  const logins = new Map(auth_failure_rate.map((row) => [row.date, row]));
  const byType = [...sumBy(events_per_day, (row) => row.event_type, (row) => row.count)].sort((a, b) => b[1] - a[1]);

  const errorShare = (day: string) => (events.get(day) ? (errors.get(day) ?? 0) / events.get(day)! : null);
  const highestError = Math.max(0, ...days.map((day) => errorShare(day) ?? 0));

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
      <Metric title="Events per day" question="Is everything reporting? A sudden drop means that something stopped." empty={!events_per_day.length}>
        <DailyBars
          label="Events per day" format={formatNumber} max={Math.max(1, ...events.values())}
          bars={days.map((day) => ({ date: day, value: events.get(day) ?? 0, detail: "events" }))}
        />
        <Table names={1} head={["Event type", "Events"]} rows={byType.map(([type, count]) => [code(type), formatNumber(count)])} />
      </Metric>

      <Metric title="Error rate" question="What share of each day's events are errors, and of which type?" empty={!error_rate_by_type.length}>
        <DailyBars
          label="Error rate per day" format={percent} max={highestError || 0.01}
          bars={days.map((day) => ({
            date: day, value: errorShare(day), detail: `${errors.get(day) ?? 0} of ${events.get(day) ?? 0} events`,
          }))}
        />
        <Table
          names={2} head={["Day", "Error type", "Errors", "Events that day", "Rate"]}
          rows={error_rate_by_type.map((row) => [
            dayLabel(row.date), code(row.event_type), formatNumber(row.errors), formatNumber(row.total_events), percent(row.error_rate)])}
        />
      </Metric>

      <Metric wide title="API latency" question="How long does each endpoint take to answer? Slow means 1 second or more." empty={!api_latency_per_day.length}>
        <Table
          names={2} head={["Day", "Endpoint", "Average", "95% are under", "Slowest", "Slow calls", "Calls (estimate)"]}
          rows={[...api_latency_per_day].sort((a, b) => b.date.localeCompare(a.date) || b.avg_ms - a.avg_ms).map((row) => [
            dayLabel(row.date), code(`${row.method} ${row.endpoint}`), milliseconds(row.avg_ms), milliseconds(row.p95_ms),
            milliseconds(row.max_ms), percent(row.slow_share), formatNumber(row.estimated_calls)])}
        />
        <p className="text-xs text-slate-500">
          The backoffice records every slow call and 1 in 10 of the rest. The averages correct for that, but with few calls they are only a guide.
        </p>
      </Metric>

      <Metric wide title="Failed logins" question="What share of the logins fail? A jump means an attack or a broken login." empty={!auth_failure_rate.length}>
        <DailyBars
          label="Failed logins per day" format={percent} max={1}
          bars={days.map((day) => {
            const row = logins.get(day);
            return { date: day, value: row?.failure_rate ?? null, detail: row ? `${row.failed} of ${row.attempts} logins` : "no logins" };
          })}
        />
        <Table
          names={1} head={["Day", "Logins", "Failed", "Rate"]}
          rows={auth_failure_rate.map((row) => [dayLabel(row.date), formatNumber(row.attempts), formatNumber(row.failed), percent(row.failure_rate)])}
        />
      </Metric>
    </div>
  );
}

export function ReportDashboard() {
  const [days, setDays] = useState<Days | null>(null); // null = the API's default, the last 7 days
  const [form, setForm] = useState<Days>({ from: "", to: "" });
  const [problem, setProblem] = useState<string | null>(null);
  const load = useCallback(() => getReport(days), [days]);
  const { data: report, error, reload } = useLoad(load);

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = daysProblem(form);
    setProblem(found);
    if (!found) setDays({ ...form });
  }

  function lastWeek() {
    setForm({ from: "", to: "" });
    setProblem(null);
    setDays(null);
  }

  return (
    <div className="space-y-6">
      <form onSubmit={submit} noValidate className="flex flex-wrap items-end gap-3">
        {(["from", "to"] as const).map((key) => (
          <label key={key} className="text-sm font-medium text-slate-700">
            {key === "from" ? "First day" : "Last day"}
            <input type="date" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} className={inputClass(problem ?? undefined)} />
          </label>
        ))}
        <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500">Show</button>
        <button type="button" onClick={lastWeek} className="rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">Last 7 days</button>
      </form>
      {problem && <p role="alert" className="text-sm text-rose-600">{problem}</p>}
      {error && <ErrorBox onRetry={reload}>Couldn&apos;t load the report. {error}</ErrorBox>}
      {!report && !error && <LoadingRows label="Loading the report" />}
      {report && !error && (
        <>
          <p data-testid="period" className="text-sm text-slate-600">
            Showing <strong className="text-slate-900">{moment(report.period.from)}</strong> to{" "}
            <strong className="text-slate-900">{moment(report.period.to)}</strong> (UTC)
          </p>
          <Metrics report={report} />
        </>
      )}
    </div>
  );
}
