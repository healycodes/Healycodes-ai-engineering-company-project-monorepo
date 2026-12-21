/** Client for the supplier directory endpoints in services/api. */
import { API_URL } from "./incidents";

export const COUNTRIES = ["Spain", "USA"] as const;
export const CATEGORIES = [
  "job_boards",
  "ats_software",
  "assessment_tools",
  "training_platforms",
  "payroll_and_hr_software",
  "video_interview",
  "background_check",
  "office_and_facilities",
  "it_and_software_licenses",
] as const;
export const STATUSES = ["active", "suspended"] as const;
export const CURRENCY_BY_COUNTRY = { Spain: "EUR", USA: "USD" } as const;

export type Country = (typeof COUNTRIES)[number];
export type Category = (typeof CATEGORIES)[number];
export type SupplierStatus = (typeof STATUSES)[number];

export interface Supplier {
  id: number;
  name: string;
  country: Country;
  categories: Category[];
  monthly_rate: number;
  currency: "EUR" | "USD";
  updated_at: string;
  status: SupplierStatus;
  contract_renewal_date: string | null;
  contact_email: string | null;
  notes: string | null;
}

export interface NewSupplier {
  name: string;
  country: Country;
  categories: Category[];
  monthly_rate: number;
  currency: "EUR" | "USD";
  status: SupplierStatus;
  contract_renewal_date?: string;
  contact_email?: string;
  notes?: string;
}

const CATEGORY_LABELS: Record<Category, string> = {
  job_boards: "Job boards",
  ats_software: "ATS software",
  assessment_tools: "Assessment tools",
  training_platforms: "Training platforms",
  payroll_and_hr_software: "Payroll & HR software",
  video_interview: "Video interview",
  background_check: "Background check",
  office_and_facilities: "Office & facilities",
  it_and_software_licenses: "IT & software licenses",
};

export const categoryLabel = (c: string) => CATEGORY_LABELS[c as Category] ?? c;

/** Turns FastAPI error bodies (string or 422 list) into one readable message. */
async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail
        .map((e: { loc?: (string | number)[]; msg?: string }) => {
          const field = e.loc?.filter((p) => p !== "body").join(".");
          return field ? `${field}: ${e.msg?.replace(/^Value error, /, "")}` : e.msg;
        })
        .join(" · ");
    }
  } catch {
    /* not JSON */
  }
  return `The server answered ${res.status}.`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: init?.body ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new Error(`Could not reach the API at ${API_URL}. Is services/api running?`);
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.status === 204 ? (undefined as T) : res.json();
}

export function listSuppliers(filters: { country?: string; category?: string }): Promise<Supplier[]> {
  const params = new URLSearchParams();
  if (filters.country) params.set("country", filters.country);
  if (filters.category) params.set("category", filters.category);
  const qs = params.toString();
  return request(`/suppliers${qs ? `?${qs}` : ""}`);
}

export const createSupplier = (body: NewSupplier) =>
  request<Supplier>("/suppliers", { method: "POST", body: JSON.stringify(body) });

export const updateRate = (id: number, monthly_rate: number) =>
  request<Supplier>(`/suppliers/${id}/rate`, { method: "PATCH", body: JSON.stringify({ monthly_rate }) });

export const updateStatus = (id: number, status: SupplierStatus) =>
  request<Supplier>(`/suppliers/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });

/** Days from today until the renewal date (negative = already passed). */
export function daysUntil(date: string | null, today = new Date()): number | null {
  if (!date) return null;
  const target = new Date(`${date}T00:00:00`);
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((target.getTime() - start.getTime()) / 86_400_000);
}
