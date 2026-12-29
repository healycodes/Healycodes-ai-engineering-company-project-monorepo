/**
 * Login session in the browser. No HTTP here (all requests live in lib/api.ts).
 *
 * The JWT from the Nexova account API is kept in localStorage. Next.js
 * middleware runs on the server and can't read it, so route protection is a
 * client guard (components/auth/RequireAuth.tsx).
 */

export const TOKEN_KEY = "nexova.tracker.token";
const AUTH_EVENT = "nexova-auth-change";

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
    // Storage blocked: nothing to clear.
  }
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

/** Only allow paths inside this app as a return target. */
export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "/";
  if (value.startsWith("/login") || value.startsWith("/register")) return "/";
  return value;
}

export function nextFromUrl(): string {
  return safeNext(new URLSearchParams(window.location.search).get("next"));
}

// Set once we are leaving for /login, so the auth-change event that clearToken()
// fires can't call sendToLogin() again (that would loop).
let leaving = false;

/** Clear the session and go to /login, coming back here after logging in. */
export function sendToLogin(reason?: "expired"): void {
  if (leaving) return;
  leaving = true;
  const params = new URLSearchParams({ next: safeNext(window.location.pathname + window.location.search) });
  if (reason) params.set("reason", reason);
  const target = `/login?${params}`;
  clearToken();
  if (!window.location.pathname.startsWith("/login")) window.location.replace(target); // replace: Back must not reopen the protected page
}

/** Remove the token and go to /login (replace, so Back can't reopen a protected view). */
export function logout(): void {
  leaving = true;
  clearToken();
  window.location.replace("/login");
}

/** Same password rules as the API: 8 to 72 characters. */
export function passwordProblem(password: string): string | undefined {
  if (password.length < 8) return "Use at least 8 characters.";
  if (password.length > 72) return "Use 72 characters or fewer.";
  // bcrypt reads at most 72 bytes; accented letters and emoji take 2 to 4 bytes each.
  if (new TextEncoder().encode(password).length > 72) return "Too long: use fewer accented letters or emoji.";
  return undefined;
}
