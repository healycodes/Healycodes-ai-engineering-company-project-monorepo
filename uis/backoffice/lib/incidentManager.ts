/** Client for the centralized incident manager (services/api /api/incidents, login required). */
import { authJson } from "./auth";

export const STATUSES = ["open", "in_progress", "resolved", "discarded"] as const;
export const ORIGINS = ["customer", "branch", "internal"] as const;
export const CATEGORIES = [
  "technical_failure",
  "process_error",
  "client_complaint",
  "candidate_issue",
  "staff_issue",
  "sla_breach",
  "data_quality",
  "other",
] as const;
export const BRANCHES = ["central", "valencia_operations", "miami_office", "remote"] as const;

export type Status = (typeof STATUSES)[number];
export type Origin = (typeof ORIGINS)[number];
export type Category = (typeof CATEGORIES)[number];
export type Branch = (typeof BRANCHES)[number];

export const STATUS_LABELS: Record<Status, string> = {
  open: "Open",
  in_progress: "In progress",
  resolved: "Resolved",
  discarded: "Discarded",
};
export const ORIGIN_LABELS: Record<Origin, string> = {
  customer: "Customer",
  branch: "Branch",
  internal: "Internal",
};
export const CATEGORY_LABELS: Record<Category, string> = {
  technical_failure: "Technical failure",
  process_error: "Process error",
  client_complaint: "Client complaint",
  candidate_issue: "Candidate issue",
  staff_issue: "Staff issue",
  sla_breach: "SLA breach",
  data_quality: "Data quality",
  other: "Other",
};
/** Office names exactly as the BRIEFING lists them. */
export const BRANCH_LABELS: Record<Branch, string> = {
  central: "Central — Valencia HQ",
  valencia_operations: "Valencia — Operations",
  miami_office: "Miami Office",
  remote: "Remote (no fixed office)",
};

/** Same rules as the API: where each status can go next. */
export const NEXT_STATUSES: Record<Status, Status[]> = {
  open: ["in_progress", "discarded"],
  in_progress: ["resolved", "discarded"],
  resolved: [],
  discarded: [],
};

export const TITLE_MAX = 120;

export interface Incident {
  id: number;
  title: string;
  description: string;
  category: Category;
  status: Status;
  origin: Origin;
  branch: Branch;
  created_at: string;
  updated_at: string;
}

export interface NewIncident {
  title: string;
  description: string;
  category: Category;
  origin: Origin;
  branch: Branch;
}

export interface Summary {
  total: number;
  by_status: Record<Status, number>;
  by_category: Record<Category, number>;
  by_origin: Record<Origin, number>;
  by_branch: Record<Branch, number>;
}

export interface Filters {
  status?: Status | "";
  origin?: Origin | "";
  branch?: Branch | "";
}

export function listIncidents(filters: Filters = {}): Promise<Incident[]> {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(filters)) if (v) params.set(k, v);
  const qs = params.toString();
  return authJson<Incident[]>(`/api/incidents${qs ? `?${qs}` : ""}`);
}

export function createIncident(body: NewIncident): Promise<Incident> {
  return authJson<Incident>("/api/incidents", { method: "POST", body: JSON.stringify(body) });
}

export function changeStatus(id: number, status: Status): Promise<Incident> {
  return authJson<Incident>(`/api/incidents/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
}

export function getSummary(): Promise<Summary> {
  return authJson<Summary>("/api/incidents/summary");
}
