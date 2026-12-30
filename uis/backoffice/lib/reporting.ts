/** Client for the business reports (/reporting in services/api). Weeks start on Monday, in UTC. */
import { ApiError, authJson } from "./auth";

export type Office = "valencia" | "miami";

export interface Entry {
  office: Office;
  programme_id: string;
  total_material_cost: number;
  kits_delivered_count: number;
  shortage_events_count: number;
  cost_variance_events_count: number;
  currency: "EUR" | "USD";
}

export interface WeeklyReport { week_start: string; entries: Entry[] }

export interface PipelineRun { status: "running" | "completed" | "failed"; window_start: string; window_end: string; warnings: string[] }

export type Kpi = "total_material_cost" | "kits_delivered_count" | "shortage_events_count" | "cost_variance_events_count";

/** Same names as in the BRIEFING ("KPIs to Measure"), each with one sentence for someone outside technology. */
export const KPIS: { key: Kpi; name: string; meaning: string; one: string; many: string }[] = [
  { key: "total_material_cost", name: "Material Cost per Office/Programme", one: "spent", many: "spent",
    meaning: "What each office paid suppliers for training and onboarding material." },
  { key: "kits_delivered_count", name: "Kits Delivered", one: "delivery", many: "deliveries",
    meaning: "Deliveries of kits and certificates to clients, candidates, consultants and agents." },
  { key: "shortage_events_count", name: "Shortage Frequency", one: "shortage", many: "shortages",
    meaning: "How many times material fell below its minimum stock. It may be time to reorder." },
  { key: "cost_variance_events_count", name: "Cost Variance Frequency", one: "unusual price", many: "unusual prices",
    meaning: "How many times a supplier charged much more or much less than usual." },
];

export const OFFICES: { id: Office; name: string; currency: "EUR" | "USD" }[] = [
  { id: "valencia", name: "Valencia", currency: "EUR" },
  { id: "miami", name: "Miami", currency: "USD" },
];

const DAY_MS = 86_400_000;

export function addWeeks(week: string, weeks: number): string {
  return new Date(Date.parse(`${week}T00:00:00Z`) + weeks * 7 * DAY_MS).toISOString().slice(0, 10);
}

/** The last week that is over. The report never has the current one. */
export function lastClosedWeek(now = new Date()): string {
  const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const monday = today - ((now.getUTCDay() + 6) % 7) * DAY_MS;
  return addWeeks(new Date(monday).toISOString().slice(0, 10), -1);
}

const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** "2026-12-21" → "Monday 21 December 2026 to Sunday 27 December 2026" */
export function weekLabel(week: string): string {
  const start = Date.parse(`${week}T00:00:00Z`);
  return `Monday ${day.format(start)} to Sunday ${day.format(start + 6 * DAY_MS)}`;
}

/** "b2b-sales" → "B2B sales" */
export function programmeName(id: string): string {
  const words = id.replaceAll("-", " ").replace(/\bb2b\b/g, "B2B");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function amount(value: number, kpi: Kpi, currency: "EUR" | "USD"): string {
  if (kpi !== "total_material_cost") return value.toLocaleString("en-US");
  return value.toLocaleString("en-US", { style: "currency", currency });
}

/** The programmes of an office for one KPI, highest first, and their total. Offices are never added together. */
export function officeKpi(entries: Entry[], office: Office, kpi: Kpi) {
  const rows = entries
    .filter((entry) => entry.office === office)
    .map((entry) => ({ programme: programmeName(entry.programme_id), value: entry[kpi] }))
    .sort((a, b) => b.value - a.value || a.programme.localeCompare(b.programme));
  // Cents are added as whole numbers, so 0.1 + 0.2 is 0.3.
  return { rows, total: rows.reduce((sum, row) => sum + Math.round(row.value * 100), 0) / 100 };
}

/** null = that week was never calculated, which is not the same as a week without activity. */
async function orNull<T>(request: Promise<T>): Promise<T | null> {
  try {
    return await request;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export const getWeeklyReport = (week: string | null) =>
  orNull(authJson<WeeklyReport>(`/reporting/weekly-office-program-performance${week ? `?week_start=${week}` : ""}`));

export const getLatestRun = () => orNull(authJson<PipelineRun>("/reporting/pipeline-runs/latest"));

/** Silence must not look like good news: says so when the newest report isn't last week's. */
export function staleMessage(latest: WeeklyReport | null, now = new Date()): string | null {
  const expected = lastClosedWeek(now);
  if (latest && latest.week_start >= expected) return null;
  return latest
    ? `The report for last week isn't ready yet. The most recent one is from the week of ${day.format(Date.parse(`${latest.week_start}T00:00:00Z`))}.`
    : null;
}
