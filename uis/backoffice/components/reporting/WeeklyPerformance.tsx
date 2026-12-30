"use client";

import { useCallback, useState } from "react";
import { ErrorBox, LoadingRows, useLoad } from "@/components/inventory/shared";
import { Card } from "@/components/ui/Card";
import {
  addWeeks, amount, getLatestRun, getWeeklyReport, KPIS, lastClosedWeek, OFFICES, officeKpi, staleMessage, weekLabel,
  type Entry, type Kpi,
} from "@/lib/reporting";

/** One office, one KPI. Each office has its own scale: euros and dollars can't be compared by length. */
function OfficeKpi({ entries, office, kpi, one, many }: {
  entries: Entry[]; office: (typeof OFFICES)[number]; kpi: Kpi; one: string; many: string;
}) {
  const { rows, total } = officeKpi(entries, office.id, kpi);
  const max = Math.max(...rows.map((row) => row.value), 0) || 1;
  return (
    <div className="min-w-0">
      <h3 className="text-sm font-medium text-slate-600">{office.name}</h3>
      <p className="mt-1 text-2xl font-semibold text-slate-900">
        {amount(total, kpi, office.currency)} <span className="text-sm font-normal text-slate-500">{total === 1 ? one : many}</span>
      </p>
      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">No activity this week.</p>
      ) : (
        <ul className="mt-3 space-y-3">
          {rows.map((row) => (
            <li key={row.programme} className="text-sm">
              <span className="flex justify-between gap-3">
                <span className="text-slate-600">{row.programme}</span>
                <span className="font-medium tabular-nums text-slate-900">{amount(row.value, kpi, office.currency)}</span>
              </span>
              <span aria-hidden className="mt-1 block h-2 rounded-full bg-slate-100">
                <span className="block h-2 rounded-full bg-indigo-500" style={{ width: `${(row.value / max) * 100}%` }} />
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const button = "rounded-lg bg-white px-3 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50";

export function WeeklyPerformance() {
  const [week, setWeek] = useState<string | null>(null); // null = the most recent report
  const load = useCallback(async () => ({ asked: week, report: await getWeeklyReport(week) }), [week]);
  const { data, error, reload } = useLoad(load);
  // Only adds a note about missing data. If it fails, the report still shows.
  const { data: run } = useLoad(getLatestRun);

  if (error) return <ErrorBox onRetry={reload}>Couldn&apos;t load the report. {error}</ErrorBox>;
  if (!data) return <LoadingRows label="Loading the report" />;

  const { asked, report } = data;
  if (!report && !asked) {
    return (
      <p className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
        There is no report yet. The first one will be here on Monday.
      </p>
    );
  }
  const shown = report?.week_start ?? asked!;
  const loading = week !== asked;
  const stale = asked ? null : staleMessage(report);
  // The names of the weeks with missing orders come from the pipeline, as "valencia, week of 2026-12-21: …".
  const incomplete = run?.warnings.some((warning) => warning.includes(`week of ${shown}`));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-base text-slate-900">
          <span className="block text-sm text-slate-500">Week shown</span>
          <strong data-testid="week">{weekLabel(shown)}</strong>
        </p>
        <div className="flex gap-2">
          <button type="button" className={button} disabled={loading} onClick={() => setWeek(addWeeks(shown, -1))}>← Previous week</button>
          <button type="button" className={button} disabled={loading || shown >= lastClosedWeek()} onClick={() => setWeek(addWeeks(shown, 1))}>Next week →</button>
        </div>
      </div>

      {stale && <p role="status" className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">{stale}</p>}
      {report && incomplete && (
        <p role="status" className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Some orders of this week were not recorded in the report, so the real numbers may be higher.
        </p>
      )}

      {!report ? (
        <p className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          There is no report for this week.
        </p>
      ) : (
        <>
          {report.entries.length === 0 && <p className="text-sm text-slate-600">Neither office had activity this week.</p>}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            {KPIS.map((kpi) => (
              <Card key={kpi.key} title={kpi.name} className="min-w-0">
                <p className="-mt-2 mb-5 text-sm text-slate-500">{kpi.meaning}</p>
                <div className="grid gap-6 sm:grid-cols-2">
                  {OFFICES.map((office) => (
                    <OfficeKpi key={office.id} entries={report.entries} office={office} kpi={kpi.key} one={kpi.one} many={kpi.many} />
                  ))}
                </div>
              </Card>
            ))}
          </div>
          <p className="text-xs text-slate-500">
            Valencia is in euros and Miami in US dollars, so their costs are not added together. Weeks run from Monday to Sunday, in UTC.
          </p>
        </>
      )}
    </div>
  );
}
