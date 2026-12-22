/** Client for the incident analysis endpoints in services/api. */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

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
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/incidents/analyze`, { method: "POST", body: form });
  } catch {
    throw new Error(`Could not reach the API at ${API_URL}. Is services/api running?`);
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

export async function downloadResults(): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/incidents/results/export`);
  } catch {
    throw new Error(`Could not reach the API at ${API_URL}.`);
  }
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
