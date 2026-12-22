import { getToken, sendToLogin, setToken } from "@/lib/session";
import type { Me, Profile, ProfileInput, RegisterInput, TokenResponse } from "@/types/auth";
import type {
  ApiValidationError,
  Candidate,
  CandidateFilters,
  CandidateInput,
  CandidatePatch,
  Note,
  NoteInput,
  NotesResponse,
  PaginatedCandidates,
} from "@/types/candidate";

const BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ??
  "https://playground.4geeks.com/tracker/api/v1"
).replace(/\/$/, "");

/** Error carrying a user-readable message, the HTTP status and optional per-field messages. */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public fields: Record<string, string> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const FIELD_LABELS: Record<string, string> = {
  full_name: "Full name",
  email: "Email",
  phone: "Phone",
  position: "Position",
  linkedin_url: "LinkedIn",
  cv_url: "CV link",
  experience_years: "Years of experience",
  content: "Note",
};

/** Human-readable message for each HTTP status. Never shows raw codes or server internals. */
function messageForStatus(status: number): string {
  if (status === 404) return "Candidate not found. It may have been removed.";
  if (status === 401 || status === 403) return "You don’t have permission to do this. Contact support if you think this is a mistake.";
  if (status === 409) return "This record was changed by someone else. Reload the page and try again.";
  if (status === 429) return "Too many requests right now. Wait a moment and try again.";
  if (status >= 500) return "The talent pipeline service is having trouble right now. Please try again in a few minutes.";
  return "The request couldn’t be completed. Check the details and try again.";
}

async function toApiError(res: Response): Promise<ApiError> {
  let message = messageForStatus(res.status);
  // Only 4xx bodies describe a problem the user can fix. 5xx bodies may contain
  // internal details (stack traces, SQL, paths), so they are never shown.
  if (res.status >= 400 && res.status < 500 && res.status !== 404) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // Body was not JSON. Keep the friendly status message.
    }
    if (body && typeof body === "object") {
      if ("detail" in body && Array.isArray((body as ApiValidationError).detail)) {
        message = (body as ApiValidationError).detail
          .map((d) => {
            const field = String(d?.loc?.[d.loc.length - 1] ?? "");
            return `${FIELD_LABELS[field] ?? "A field"}: ${d?.msg ?? "is not valid"}`;
          })
          .join(" · ");
      } else if ("error" in body && typeof body.error === "string" && body.error.trim()) {
        message = body.error;
      } else if ("detail" in body && typeof body.detail === "string" && body.detail.trim()) {
        message = body.detail;
      }
    }
  }
  return new ApiError(message, res.status);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "Could not reach the talent pipeline service. Check your connection and try again.",
      0,
    );
  }
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  // Scoped to the parse only: a malformed body must not surface "Unexpected token…".
  try {
    return (await res.json()) as T;
  } catch {
    throw new ApiError(
      "The service sent a response we couldn’t read. Please try again.",
      res.status,
    );
  }
}

/** Message safe to show users. Only ApiError messages are written for people. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  return "Something went wrong. Please try again.";
}

// ---- Candidates (records) -------------------------------------------------

export async function getCandidates(
  filters: CandidateFilters = {},
): Promise<PaginatedCandidates> {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.stage) params.set("stage", filters.stage);
  if (filters.search) params.set("search", filters.search);
  params.set("page", String(filters.page ?? 1));
  params.set("limit", String(filters.limit ?? 20));
  return request<PaginatedCandidates>(`/records?${params.toString()}`);
}

export async function getCandidate(id: string): Promise<Candidate> {
  return request<Candidate>(`/records/${encodeURIComponent(id)}`);
}

export async function createCandidate(input: CandidateInput): Promise<Candidate> {
  return request<Candidate>("/records", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function updateCandidate(
  id: string,
  input: CandidateInput,
): Promise<Candidate> {
  return request<Candidate>(`/records/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: JSON.stringify(input),
  });
}

export async function patchCandidate(
  id: string,
  patch: CandidatePatch,
): Promise<Candidate> {
  return request<Candidate>(`/records/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

// ---- Notes ----------------------------------------------------------------

export async function getNotes(candidateId: string): Promise<Note[]> {
  const res = await request<NotesResponse>(
    `/records/${encodeURIComponent(candidateId)}/notes`,
  );
  return res?.data ?? [];
}

export async function createNote(
  candidateId: string,
  input: NoteInput,
): Promise<Note> {
  return request<Note>(`/records/${encodeURIComponent(candidateId)}/notes`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function deleteNote(candidateId: string, noteId: string): Promise<void> {
  await request<void>(
    `/records/${encodeURIComponent(candidateId)}/notes/${encodeURIComponent(noteId)}`,
    { method: "DELETE" },
  );
}

// ---- Nexova account API (login, profile) ----------------------------------
// A different service from the Talent Tracker API above: services/api in this
// monorepo. The login token is only ever sent here, never to the tracker API.

const AUTH_BASE_URL = (process.env.NEXT_PUBLIC_AUTH_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

async function toAccountError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // Not JSON: fall back to a generic message.
  }
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string" && res.status < 500) return new ApiError(detail, res.status);
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    for (const item of detail as { loc?: (string | number)[]; msg?: string }[]) {
      const field = String(item.loc?.[item.loc.length - 1] ?? "form");
      fields[field] ??= (item.msg ?? "Invalid value").replace(/^Value error, /, "");
    }
    return new ApiError("Please fix the highlighted fields.", res.status, fields);
  }
  if (res.status >= 500) return new ApiError("The account service is having trouble. Try again in a few minutes.", res.status);
  return new ApiError("The request couldn’t be completed. Check the details and try again.", res.status);
}

async function accountRequest<T>(path: string, init: RequestInit = {}, protectedCall = true): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (protectedCall) {
    const token = getToken();
    if (!token) {
      sendToLogin();
      throw new ApiError("Please log in.", 401);
    }
    headers.set("Authorization", `Bearer ${token}`);
  }
  let res: Response;
  try {
    res = await fetch(`${AUTH_BASE_URL}${path}`, { ...init, headers, cache: "no-store" });
  } catch {
    throw new ApiError("Could not reach the Nexova account service. Is it running?", 0);
  }
  if (protectedCall && res.status === 401) {
    // Expired, tampered or revoked token: end the session.
    sendToLogin("expired");
    throw new ApiError("Your session has ended. Please log in again.", 401);
  }
  if (!res.ok) throw await toAccountError(res);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export async function login(email: string, password: string): Promise<void> {
  const { access_token } = await accountRequest<TokenResponse>(
    "/auth/login",
    { method: "POST", body: JSON.stringify({ email, password }) },
    false,
  );
  setToken(access_token);
}

/** POST /users with the optional profile fields, then log in with the same credentials. */
export async function register(input: RegisterInput): Promise<void> {
  const blankToNull = (v: string) => v.trim() || null;
  try {
    await accountRequest(
      "/users",
      {
        method: "POST",
        body: JSON.stringify({
          email: input.email.trim(),
          password: input.password,
          name: blankToNull(input.name),
          phone: blankToNull(input.phone),
          address: blankToNull(input.address),
        }),
      },
      false,
    );
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) throw new ApiError(err.message, 409, { email: err.message });
    throw err;
  }
  await login(input.email.trim(), input.password);
}

export const getMe = () => accountRequest<Me>("/auth/me");

export const updateMyProfile = (input: ProfileInput) =>
  accountRequest<Profile>("/profiles/me", {
    method: "PUT",
    body: JSON.stringify({
      name: input.name.trim() || null,
      phone: input.phone.trim() || null,
      address: input.address.trim() || null,
    }),
  });

// Password reset and change (Nexova account API) -----------------------------

/** Always resolves with the same message for any well-formed email (no account enumeration). */
export async function forgotPassword(email: string): Promise<string> {
  const { message } = await accountRequest<{ message: string }>(
    "/auth/forgot-password",
    { method: "POST", body: JSON.stringify({ email: email.trim() }) },
    false,
  );
  return message;
}

/** Uses the one-time token from the emailed link. 400 = invalid, expired or already used. */
export async function resetPassword(token: string, newPassword: string): Promise<void> {
  await accountRequest(
    "/auth/reset-password",
    { method: "POST", body: JSON.stringify({ token, new_password: newPassword }) },
    false,
  );
}

/** Ends older sessions; the API returns a fresh token for this one. */
export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  const { access_token } = await accountRequest<TokenResponse>("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  setToken(access_token);
}
