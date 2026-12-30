/**
 * TelemetryService: the only way the backoffice sends telemetry (docs/telemetry/telemetry-plan.md).
 *
 * Call track("event_type", { ...properties }) and nothing else. The service adds the rest
 * of the envelope, keeps events in a queue and sends them in batches:
 *
 * - every 10 seconds, or as soon as there are 20 events
 * - with navigator.sendBeacon when the tab is hidden or closed
 * - up to 3 more times (after 1, 2 and 4 seconds) if sending fails, then the batch is discarded
 *
 * Telemetry must never break a screen: track() does not throw.
 */
import { EVENT_PROPERTIES } from "./telemetryEvents";

export const SCHEMA_VERSION = "1.0.0";
export const FLUSH_MS = 10_000;
export const MAX_QUEUE = 20;
export const RETRY_MS = [1_000, 2_000, 4_000];

const SESSION_KEY = "nexova.telemetry.session";
const USER_KEY = "nexova.telemetry.user";

export interface TelemetryEvent {
  eventId: string;
  timestamp: string;
  sessionId: string;
  userId: string;
  event_type: string;
  schemaVersion: string;
  requestId: string;
  properties: Record<string, unknown>;
}

/** Read each time, so there is one place to change it. Empty = telemetry is off. */
const endpoint = () => process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT ?? "";

/** crypto.randomUUID() only exists on https and localhost. This also works on a plain http server. */
export function uuid(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/* ------------------------------------------------------------------ who and when */

const memory: Record<string, string> = {}; // used when the browser blocks storage

function read(area: "sessionStorage" | "localStorage", key: string): string | null {
  try {
    return window[area].getItem(key);
  } catch {
    return memory[key] ?? null;
  }
}

function write(area: "sessionStorage" | "localStorage", key: string, value: string | null): void {
  try {
    if (value === null) window[area].removeItem(key);
    else window[area].setItem(key, value);
  } catch {
    if (value === null) delete memory[key];
    else memory[key] = value;
  }
}

/** One id per tab. sessionStorage survives the page reload after login and ends with the tab. */
export function sessionId(): string {
  const current = read("sessionStorage", SESSION_KEY);
  if (current) return current;
  return newSession();
}

export function newSession(): string {
  const id = uuid();
  write("sessionStorage", SESSION_KEY, id);
  return id;
}

/** The user's uuid, or null after logging out. Shared by all tabs, like the login itself. */
export function setTelemetryUser(userUuid: string | null): void {
  write("localStorage", USER_KEY, userUuid);
}

let action = "";

/** One id per user action. It goes to the API as X-Request-ID, which joins events and API logs. */
export function requestId(): string {
  return (action ||= uuid());
}

export function newAction(): void {
  action = uuid();
}

/* ------------------------------------------------------------------ queue */

let queue: TelemetryEvent[] = [];
let timer: ReturnType<typeof setTimeout> | null = null;
let lost = 0; // events in discarded batches, reported after the next batch that works or on leaving
let lostReason: "network_error" | "http_error" = "network_error";
let leaving = false;
const waiting = new Map<TelemetryEvent[], ReturnType<typeof setTimeout>>(); // batches between retries

export function track(eventType: string, properties: Record<string, unknown>): void {
  if (typeof window === "undefined" || !endpoint()) return;
  try {
    const allowed = EVENT_PROPERTIES[eventType];
    if (!allowed) {
      console.warn(`Telemetry: "${eventType}" is not in the plan, so it was not sent.`);
      return;
    }
    queue.push({
      eventId: uuid(),
      timestamp: new Date().toISOString(),
      sessionId: sessionId(),
      userId: read("localStorage", USER_KEY) ?? "anonymous",
      event_type: eventType,
      schemaVersion: SCHEMA_VERSION,
      requestId: requestId(),
      properties: Object.fromEntries(Object.entries(properties).filter(([key]) => allowed.includes(key))),
    });
    if (leaving) sendBeacon();
    else if (queue.length >= MAX_QUEUE) flush();
    else timer ??= setTimeout(flush, FLUSH_MS);
  } catch {
    /* never break the screen */
  }
}

function takeQueue(): TelemetryEvent[] {
  if (timer) clearTimeout(timer);
  timer = null;
  const batch = queue;
  queue = [];
  return batch;
}

export function flush(): void {
  const batch = takeQueue();
  if (batch.length) void send(batch, 0);
}

async function send(batch: TelemetryEvent[], attempt: number): Promise<void> {
  let failure: typeof lostReason | null = null;
  try {
    const response = await fetch(endpoint(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ events: batch }),
    });
    if (!response.ok) failure = "http_error";
  } catch {
    failure = "network_error";
  }

  if (!failure) {
    reportLost();
  } else if (attempt < RETRY_MS.length) {
    waiting.set(batch, setTimeout(() => {
      waiting.delete(batch);
      void send(batch, attempt + 1);
    }, RETRY_MS[attempt]));
  } else {
    lost += batch.length;
    lostReason = failure;
  }
}

function reportLost(): void {
  if (!lost) return;
  const events_lost = lost;
  lost = 0;
  track("telemetry_batch_dropped", { events_lost, reason: lostReason });
}

/** The browser finishes a beacon even after the page is gone. A normal request would be cancelled. */
function sendBeacon(): void {
  const events = takeQueue();
  for (const [batch, retry] of waiting) {
    clearTimeout(retry);
    events.unshift(...batch);
  }
  waiting.clear();
  if (!events.length) return;
  const body = new Blob([JSON.stringify({ events })], { type: "application/json" });
  if (!navigator.sendBeacon(endpoint(), body)) queue = events; // refused: keep them for the next try
}

/* ------------------------------------------------------------------ page life */

/** True once the page is being closed or replaced. Requests cancelled by that are not failures. */
export const isLeaving = () => leaving;

/** Starts the listeners. Returns a function that removes them. */
export function startTelemetry(): () => void {
  const onHidden = () => {
    if (document.visibilityState === "hidden" && endpoint()) sendBeacon();
  };
  const onLeave = () => {
    leaving = true;
    reportLost();
    if (endpoint()) sendBeacon();
  };
  const onReturn = () => {
    leaving = false; // the browser can bring a closed page back with the Back button
  };
  document.addEventListener("visibilitychange", onHidden);
  window.addEventListener("pagehide", onLeave);
  window.addEventListener("pageshow", onReturn);
  document.addEventListener("click", newAction, true);
  document.addEventListener("submit", newAction, true);
  return () => {
    document.removeEventListener("visibilitychange", onHidden);
    window.removeEventListener("pagehide", onLeave);
    window.removeEventListener("pageshow", onReturn);
    document.removeEventListener("click", newAction, true);
    document.removeEventListener("submit", newAction, true);
  };
}

/* ------------------------------------------------------------------ limits and clean values */

const recent = new Map<string, number[]>();

/** False when `key` already happened `max` times in the last `windowMs`. */
export function underLimit(key: string, max: number, windowMs: number): boolean {
  const now = Date.now();
  const times = (recent.get(key) ?? []).filter((time) => now - time < windowMs);
  if (times.length >= max) return false;
  recent.set(key, [...times, now]);
  return true;
}

/** "/users/42?token=abc" → "/users/{id}". Numbers and everything after "?" never leave the browser. */
export function pathPattern(path: string): string {
  return path.split(/[?#]/)[0].replace(/\/\d+(?=\/|$)/g, "/{id}") || "/";
}

/** Short, stable code that groups equal errors without sending their text (FNV-1a, 48 bits). */
export function fingerprint(text: string): string {
  let a = 0x811c9dc5;
  let b = 0x01000193;
  for (let i = 0; i < text.length; i++) {
    a = Math.imul(a ^ text.charCodeAt(i), 0x01000193);
    b = Math.imul(b ^ text.charCodeAt(i), 0x5bd1e995);
  }
  return (a >>> 0).toString(16).padStart(8, "0") + ((b >>> 0) & 0xffff).toString(16).padStart(4, "0");
}

export const percentChange = (before: number, after: number) =>
  Math.round(((after - before) / before) * 10_000) / 100;

/* ------------------------------------------------------------------ technical events */

export type ErrorKind = "error" | "unhandled_rejection" | "error_boundary";

export function trackError(error: unknown, kind: ErrorKind): void {
  if (leaving) return;
  const isError = error instanceof Error;
  const name = isError && /^[A-Za-z]{1,60}$/.test(error.name) ? error.name : "UnknownError";
  const line = isError ? (error.stack?.split("\n").find((l) => /:\d+:\d+/.test(l)) ?? "") : "";
  // Only the file, line and column. The message can contain what a person typed, so it is not sent.
  const source = (line.match(/([^/\\\s()]+:\d+:\d+)/)?.[1] ?? "unknown").slice(0, 160);
  const code = fingerprint(`${name}|${source}`);
  if (!underLimit(`error:${code}`, 5, 60_000)) return;
  track("frontend_error_captured", {
    route: pathPattern(window.location.pathname), error_name: name, fingerprint: code, source, kind,
  });
}

export const SLOW_MS = 1_000;
export const SAMPLE_RATE = 0.1;

/** fetch() for the API that also records how it went. Used by lib/auth.ts for every call. */
export async function measuredFetch(url: string, path: string, init: RequestInit): Promise<Response> {
  const started = performance.now();
  const method = init.method ?? "GET";
  const endpointName = pathPattern(path);
  const failed = (status: number | null) => {
    if (!leaving && underLimit(`api:${endpointName}`, 10, 60_000)) {
      track("api_request_failed", {
        endpoint: endpointName, method, status, duration_ms: Math.round(performance.now() - started),
      });
    }
  };
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (error) {
    failed(null);
    throw error;
  }
  if (response.status >= 500) failed(response.status);
  const duration_ms = Math.round(performance.now() - started);
  const slow = duration_ms >= SLOW_MS;
  if (slow || Math.random() < SAMPLE_RATE) {
    track("api_latency_recorded", {
      endpoint: endpointName, method, status: response.status, duration_ms, sample_rate: slow ? 1 : SAMPLE_RATE,
    });
  }
  return response;
}

/* ------------------------------------------------------------------ forms */

const dirtyForms = new Set<object>();
export const hasUnsavedForm = () => dirtyForms.size > 0;

/** Follows one visit to a form. The React side is components/telemetry/useFormTelemetry.ts. */
export function createFormTracker(form: string) {
  const self = {};
  let startedAt = 0;
  let completed = 0;
  let error = false;
  return {
    /** Call it on every change, with the number of fields that have a value. */
    changed(fieldsCompleted: number) {
      if (!startedAt) startedAt = Date.now();
      completed = fieldsCompleted;
      dirtyForms.add(self);
    },
    failed(fields: string[], source: "browser" | "api", productId?: number) {
      error = true;
      const names = [...new Set(fields)].filter((field) => /^[a-z_]{1,40}$/.test(field)).slice(0, 12);
      if (!names.length) return;
      track("form_validation_failed", {
        form, fields: names, error_source: source, ...(productId ? { product_id: productId } : {}),
      });
    },
    saved() {
      startedAt = 0;
      error = false;
      dirtyForms.delete(self);
    },
    /** The page is left. Only counts if something was changed and not saved. */
    left() {
      if (startedAt) {
        track("form_abandoned", {
          form, fields_completed: completed, seconds_open: Math.round((Date.now() - startedAt) / 1000), had_error: error,
        });
      }
      startedAt = 0;
      error = false;
      dirtyForms.delete(self);
    },
  };
}
export type FormTracker = ReturnType<typeof createFormTracker>;
