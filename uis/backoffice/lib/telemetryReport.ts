/** Client for GET /telemetry/report in services/api. Days are UTC days, like in the report. */
import { authJson } from "./auth";

export interface EventCount { date: string; event_type: string; count: number }
export interface ErrorRate { date: string; event_type: string; errors: number; total_events: number; error_rate: number }
export interface Latency {
  date: string; endpoint: string; method: string; samples: number; estimated_calls: number;
  avg_ms: number; p95_ms: number; max_ms: number; slow_share: number;
}
export interface LoginFailures { date: string; attempts: number; failed: number; failure_rate: number }

export interface TelemetryReport {
  period: { from: string; to: string };
  metrics: {
    events_per_day: EventCount[];
    error_rate_by_type: ErrorRate[];
    api_latency_per_day: Latency[];
    auth_failure_rate: LoginFailures[];
  };
}

/** What the page asks for: whole days, both included. Empty = the API's default, the last 7 days. */
export interface Days { from: string; to: string }

const DAY_MS = 86_400_000;
const iso = (time: number) => new Date(time).toISOString();
export const dayOf = (time: number) => iso(time).slice(0, 10);

export function daysProblem({ from, to }: Days): string | null {
  if (!from || !to) return "Choose both days.";
  if (from > to) return "The first day must be before the last one.";
  return null;
}

export function getReport(days: Days | null): Promise<TelemetryReport> {
  if (!days) return authJson("/telemetry/report");
  const params = new URLSearchParams({
    start_date: `${days.from}T00:00:00Z`,
    // The API leaves the end out, so the last day is included by ending when the next one starts.
    end_date: iso(Date.parse(`${days.to}T00:00:00Z`) + DAY_MS),
  });
  return authJson(`/telemetry/report?${params}`);
}

/** Every day of the period, also those without events: a gap has to be visible. */
export function daysIn(period: TelemetryReport["period"]): string[] {
  const first = Date.parse(`${dayOf(Date.parse(period.from))}T00:00:00Z`);
  const end = Date.parse(period.to);
  return Array.from({ length: Math.max(0, Math.ceil((end - first) / DAY_MS)) }, (_, i) => dayOf(first + i * DAY_MS));
}

/** Adds up `amount` for each `key`. */
export function sumBy<T>(rows: T[], key: (row: T) => string, amount: (row: T) => number): Map<string, number> {
  const totals = new Map<string, number>();
  for (const row of rows) totals.set(key(row), (totals.get(key(row)) ?? 0) + amount(row));
  return totals;
}

/** Top of a chart's axis: the next 1, 2 or 5 followed by zeros (79 → 100, 0.106 → 0.2). */
export function roundUp(max: number): number {
  if (max <= 0) return 1;
  const unit = 10 ** Math.floor(Math.log10(max));
  const step = [1, 2, 5, 10].find((n) => n * unit >= max * (1 - 1e-9)) ?? 10;
  return Number((step * unit).toPrecision(1));
}

export const percent = (share: number) => `${(share * 100).toLocaleString("en-US", { maximumFractionDigits: 1 })}%`;
export const milliseconds = (ms: number) => `${Math.round(ms).toLocaleString("en-US")} ms`;
