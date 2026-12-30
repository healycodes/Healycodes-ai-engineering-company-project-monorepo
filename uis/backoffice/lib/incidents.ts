/** Client for the incident analysis endpoints in services/api (protected: sent with the login token). */
import { authFetch } from "./auth";
import { track } from "./telemetry";

export interface CountRow {
  count: number;
  percent: number;
}

export interface IncidentSummary {
  company: string;
  source_file: string;
  totals: { total_records: number; valid_records: number; invalid_records: number };
  invalid_by_rule: { rule: string; label: string; count: number }[];
  invalid_details: { row: number; ticket_id: string; rules: string[] }[];
  by_category: (CountRow & { category: string })[];
  by_status: (CountRow & { status: string })[];
  satisfaction: {
    closed_tickets: number;
    scored_tickets: number;
    average: number | null;
    distribution: { score: number; label: string; count: number }[];
  };
}

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") return body.detail;
  } catch {
    /* not JSON */
  }
  return `The server answered ${res.status}.`;
}

export async function analyzeIncidents(file: File): Promise<IncidentSummary> {
  const form = new FormData();
  form.append("file", file);
  const started = performance.now();
  const record = (outcome: "analyzed" | "rejected", total_records: number, invalid_records: number) =>
    track("incident_file_analyzed", {
      outcome, total_records, invalid_records, duration_ms: Math.round(performance.now() - started),
    });
  const res = await authFetch("/api/incidents/analyze", { method: "POST", body: form });
  if (!res.ok) {
    if (res.status < 500) record("rejected", 0, 0); // a 5xx is already an api_request_failed
    throw new Error(await errorMessage(res));
  }
  const summary: IncidentSummary = await res.json();
  record("analyzed", summary.totals.total_records, summary.totals.invalid_records);
  return summary;
}

export async function downloadResults(): Promise<void> {
  const res = await authFetch("/api/incidents/results/export");
  if (!res.ok) throw new Error(await errorMessage(res));
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "results.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
