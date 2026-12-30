/**
 * Frontend side of the JWT contract with services/api.
 *
 * - The token lives in localStorage under TOKEN_KEY.
 * - authFetch() adds `Authorization: Bearer <token>` to every protected call.
 * - Any 401 from the API clears the token and sends the user to /login.
 * - Login, session and password events are recorded here, not in each page.
 */
import {
  hasUnsavedForm, measuredFetch, newSession, pathPattern, requestId, sessionId, setTelemetryUser, track,
} from "./telemetry";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
export const TOKEN_KEY = "nexova.backoffice.token";
const AUTH_EVENT = "nexova-auth-change";

export type Role = "admin" | "manager" | "user";

export interface Profile {
  id: number;
  user_id: number;
  name: string | null;
  phone: string | null;
  address: string | null;
}

export interface Me {
  id: number;
  uuid: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  profile: Profile | null;
}

export interface ProfileInput {
  name: string;
  phone: string;
  address: string;
}

export interface RegisterInput extends ProfileInput {
  email: string;
  password: string;
}

/** Error with optional per-field messages (from 422 validation or 409 conflicts). */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

/* ------------------------------------------------------------------ token storage */

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export function clearToken(): void {
  try {
    window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage blocked: nothing to clear */
  }
  setTelemetryUser(null);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export function onAuthChange(listener: () => void): () => void {
  const handler = (e: Event) => {
    if (e instanceof StorageEvent && e.key !== null && e.key !== TOKEN_KEY) return;
    listener();
  };
  window.addEventListener(AUTH_EVENT, handler);
  window.addEventListener("storage", handler); // logout in another tab
  return () => {
    window.removeEventListener(AUTH_EVENT, handler);
    window.removeEventListener("storage", handler);
  };
}

/* ------------------------------------------------------------------ redirects */

/** Only allow same-app paths as a return target (never another site). */
export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "/";
  if (value.startsWith("/login") || value.startsWith("/register")) return "/";
  return value;
}

export function loginUrl(reason?: "expired"): string {
  const here = window.location.pathname + window.location.search;
  const params = new URLSearchParams({ next: safeNext(here) });
  if (reason) params.set("reason", reason);
  return `/login?${params}`;
}

// Set once we are leaving for /login, so the auth-change event that clearToken()
// fires can't call sendToLogin() again (that would loop).
let leaving = false;

/** Clear the session and go to the login page (back to this page after logging in). */
export function sendToLogin(reason?: "expired"): void {
  if (leaving) return;
  leaving = true;
  if (reason === "expired") {
    track("session_expired", { route: pathPattern(window.location.pathname), had_unsaved_form: hasUnsavedForm() });
  }
  const target = loginUrl(reason);
  clearToken();
  if (!window.location.pathname.startsWith("/login")) window.location.replace(target); // replace: Back must not reopen the protected page
}

/* ------------------------------------------------------------------ requests */

async function readError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    /* not JSON */
  }
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return new ApiError(detail, res.status);
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    // { message, errors: [{ field, message }] } from the incident manager
    const d = detail as { message?: string; errors?: { field: string; message: string }[] };
    const fields: Record<string, string> = {};
    for (const e of d.errors ?? []) fields[e.field] ??= e.message;
    return new ApiError(d.message ?? "Please fix the highlighted fields.", res.status, fields);
  }
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    for (const item of detail as { loc?: (string | number)[]; msg?: string }[]) {
      const field = String(item.loc?.[item.loc.length - 1] ?? "form");
      fields[field] ??= (item.msg ?? "Invalid value").replace(/^Value error, /, "");
    }
    return new ApiError("Please fix the highlighted fields.", res.status, fields);
  }
  return new ApiError(`The server answered ${res.status}.`, res.status);
}

/**
 * fetch() for protected API routes: attaches the token and handles 401
 * by clearing the session and redirecting to /login. `baseUrl` is only for
 * modules whose API can run at another address (see lib/inventory.ts).
 */
export async function authFetch(path: string, init: RequestInit = {}, baseUrl = API_URL): Promise<Response> {
  const token = getToken();
  if (!token) {
    sendToLogin();
    throw new ApiError("Please log in.", 401);
  }
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${token}`);
  // The API uses these to join its own events and logs with the ones recorded here.
  headers.set("X-Session-ID", sessionId());
  headers.set("X-Request-ID", requestId());
  let res: Response;
  try {
    res = await measuredFetch(`${baseUrl}${path}`, path, { ...init, headers });
  } catch {
    throw new ApiError(`Could not reach the API at ${baseUrl}. Is services/api running?`, 0);
  }
  if (res.status === 401) {
    sendToLogin("expired");
    throw new ApiError("Your session has expired. Please log in again.", 401);
  }
  return res;
}

/** authFetch + JSON body + readable errors. */
export async function authJson<T>(path: string, init: RequestInit = {}, baseUrl = API_URL): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && typeof init.body === "string") headers.set("Content-Type", "application/json");
  const res = await authFetch(path, { ...init, headers }, baseUrl);
  if (!res.ok) throw await readError(res);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

async function publicJson<T>(path: string, body: unknown): Promise<T> {
  let res: Response;
  try {
    res = await measuredFetch(`${API_URL}${path}`, path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError(`Could not reach the API at ${API_URL}. Is services/api running?`, 0);
  }
  if (!res.ok) throw await readError(res);
  return res.json();
}

/* ------------------------------------------------------------------ auth actions */

export async function login(email: string, password: string): Promise<void> {
  let access_token: string;
  try {
    ({ access_token } = await publicJson<{ access_token: string }>("/auth/login", { email, password }));
  } catch (error) {
    failedLogins += 1;
    track("user_login_failed", { reason: loginFailure(error), attempt: failedLogins });
    throw error;
  }
  failedLogins = 0;
  setToken(access_token);
  newSession();
  try {
    setTelemetryUser((await getMe()).uuid);
  } catch {
    /* the login worked, so telemetry must not stop it */
  }
  track("user_login_succeeded", {
    after_expiry: new URLSearchParams(window.location.search).get("reason") === "expired",
  });
}

let failedLogins = 0;

/** Only the reason. The email and the password are never part of an event. */
function loginFailure(error: unknown): string {
  const status = error instanceof ApiError ? error.status : 500;
  if (status === 0) return "network_error";
  return { 401: "invalid_credentials", 403: "account_disabled", 422: "invalid_format" }[status] ?? "server_error";
}

/** POST /users (with optional profile fields), then log in with the same credentials. */
export async function register(input: RegisterInput): Promise<void> {
  const blankToNull = (v: string) => (v.trim() ? v.trim() : null);
  try {
    await publicJson("/users", {
      email: input.email.trim(),
      password: input.password,
      name: blankToNull(input.name),
      phone: blankToNull(input.phone),
      address: blankToNull(input.address),
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      throw new ApiError(error.message, 409, { email: error.message });
    }
    throw error;
  }
  track("user_registered", { profile_completed: Boolean(input.name.trim() && input.phone.trim() && input.address.trim()) });
  await login(input.email.trim(), input.password);
}

/** Remove the token and go to /login. `replace` so Back can't return to a protected view. */
export function logout(): void {
  leaving = true;
  clearToken();
  window.location.replace("/login");
}

export const getMe = () => authJson<Me>("/auth/me");

export const updateMyProfile = (input: ProfileInput) =>
  authJson<Profile>("/profiles/me", {
    method: "PUT",
    body: JSON.stringify({
      name: input.name.trim() || null,
      phone: input.phone.trim() || null,
      address: input.address.trim() || null,
    }),
  });

/* ------------------------------------------------------------------ passwords */

/** Always resolves with the same message for any well-formed email (no account enumeration). */
export async function forgotPassword(email: string): Promise<string> {
  const { message } = await publicJson<{ message: string }>("/auth/forgot-password", { email: email.trim() });
  track("password_reset_requested", {}); // the same whether or not the address is registered
  return message;
}

/** Uses the one-time token from the emailed link. 400 = invalid, expired or already used. */
export async function resetPassword(token: string, newPassword: string): Promise<void> {
  try {
    await publicJson("/auth/reset-password", { token, new_password: newPassword });
  } catch (error) {
    if (error instanceof ApiError && error.status === 400) {
      const reason = /expired/.test(error.message) ? "expired" : /already/.test(error.message) ? "already_used" : "invalid";
      track("password_reset_failed", { reason });
    }
    throw error;
  }
}

/** Changing the password ends older sessions; the API returns a fresh token for this one. */
export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  const { access_token } = await authJson<{ access_token: string }>("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  setToken(access_token);
}

/** Same rules as the API: 8 to 72 characters, and no more than 72 bytes. */
export function passwordProblem(password: string): string | undefined {
  if (password.length < 8) return "Use at least 8 characters.";
  if (password.length > 72) return "Use 72 characters or fewer.";
  // bcrypt reads at most 72 bytes; accented letters and emoji take 2 to 4 bytes each.
  if (new TextEncoder().encode(password).length > 72) return "Too long: use fewer accented letters or emoji.";
  return undefined;
}
