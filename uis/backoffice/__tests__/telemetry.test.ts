/** lib/telemetry.ts: envelope, allowlist, queue, retries and beacon. Plus the events of lib/auth and lib/inventory. */
import { readFileSync } from "fs";
import path from "path";
import { login, resetPassword, setToken } from "@/lib/auth";
import { createEntry, createExit, type AssetSummary } from "@/lib/inventory";
import {
  FLUSH_MS, MAX_QUEUE, createFormTracker, fingerprint, flush, hasUnsavedForm, newAction, pathPattern, percentChange,
  sessionId, setTelemetryUser, startTelemetry, track, trackError, underLimit, uuid, type TelemetryEvent,
} from "@/lib/telemetry";
import { EVENT_PROPERTIES } from "@/lib/telemetryEvents";

const plan = JSON.parse(readFileSync(path.join(__dirname, "../../../docs/telemetry/event-schemas.json"), "utf8")).definitions;
const ENDPOINT = "http://telemetry.test/events";
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const USER = "5c7e7173-7192-520c-90f7-cc3c2596d92a";

const reply = (status: number, body: unknown = {}) => ({ ok: status < 400, status, json: async () => body }) as Response;
const telemetryCalls = () => (global.fetch as jest.Mock).mock.calls.filter(([url]) => url === ENDPOINT);
const sent = (): TelemetryEvent[] => telemetryCalls().flatMap(([, init]) => JSON.parse(init.body).events);
const settle = async () => { for (let i = 0; i < 12; i++) await Promise.resolve(); };
const ofType = (type: string) => { flush(); return sent().filter((event) => event.event_type === type); };

/** Answers the API with `api` and telemetry with 200. */
const mockApi = (api: (url: string, init: RequestInit) => Response) => {
  global.fetch = jest.fn(async (url, init) => (url === ENDPOINT ? reply(200) : api(String(url), init as RequestInit)));
};

beforeEach(async () => {
  jest.useFakeTimers();
  process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT = ENDPOINT;
  global.fetch = jest.fn().mockResolvedValue(reply(200));
  flush(); // nothing left from the previous test
  await settle();
  (global.fetch as jest.Mock).mockClear();
  window.localStorage.clear();
  window.sessionStorage.clear();
  jest.spyOn(Math, "random").mockReturnValue(0.99); // no latency samples unless a test asks
});
afterEach(() => { jest.useRealTimers(); jest.restoreAllMocks(); });

describe("the plan", () => {
  test("every event has exactly the allowlist of event-schemas.json", () => {
    const backoffice = Object.entries<Record<string, unknown>>(plan).filter(([, value]) => value["x-source"] === "backoffice");
    expect(Object.keys(EVENT_PROPERTIES).sort()).toEqual(backoffice.map(([name]) => name).sort());
    for (const [name, value] of backoffice) {
      expect([name, [...EVENT_PROPERTIES[name]].sort()]).toEqual([name, [...(value["x-allowlist"] as string[])].sort()]);
    }
  });
});

describe("track", () => {
  test("happy: adds the whole envelope", () => {
    setTelemetryUser(USER);
    track("page_viewed", { route: "/", previous_route: null });
    flush();
    const [event] = sent();
    expect(Object.keys(event).sort()).toEqual(
      ["eventId", "event_type", "properties", "requestId", "schemaVersion", "sessionId", "timestamp", "userId"]);
    for (const key of ["eventId", "sessionId", "requestId"] as const) expect(event[key]).toMatch(UUID);
    expect(event.userId).toBe(USER);
    expect(event.schemaVersion).toBe("1.0.0");
  });

  test("happy: the time is when it happened, not when it was sent", () => {
    jest.setSystemTime(new Date("2026-12-30T10:00:00.000Z"));
    track("page_viewed", { route: "/", previous_route: null });
    jest.advanceTimersByTime(FLUSH_MS);
    expect(sent()[0].timestamp).toBe("2026-12-30T10:00:00.000Z");
  });

  test("failure: properties outside the allowlist are removed", () => {
    track("user_login_failed", { reason: "invalid_credentials", attempt: 1, email: "ana@nexova.dev", password: "x" });
    flush();
    expect(sent()[0].properties).toEqual({ reason: "invalid_credentials", attempt: 1 });
  });

  test("failure: an event that is not in the plan is not sent", () => {
    const warn = jest.spyOn(console, "warn").mockImplementation(() => {});
    track("button_clicked", {});
    flush();
    expect(sent()).toEqual([]);
    expect(warn).toHaveBeenCalled();
  });

  test("edge: without an endpoint nothing is sent and nothing breaks", () => {
    process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT = "";
    track("page_viewed", { route: "/", previous_route: null });
    flush();
    expect(global.fetch).not.toHaveBeenCalled();
  });

  test("events of one action share the request id, the next action gets another", () => {
    track("page_viewed", { route: "/a", previous_route: null });
    track("page_viewed", { route: "/b", previous_route: "/a" });
    newAction();
    track("page_viewed", { route: "/c", previous_route: "/b" });
    flush();
    const ids = sent().map((event) => event.requestId);
    expect(ids[0]).toBe(ids[1]);
    expect(ids[2]).not.toBe(ids[0]);
  });
});

describe("batches", () => {
  test("happy: one request after 10 seconds, with everything", () => {
    for (let i = 0; i < 3; i++) track("password_reset_requested", {});
    jest.advanceTimersByTime(FLUSH_MS - 1);
    expect(telemetryCalls()).toHaveLength(0);
    jest.advanceTimersByTime(1);
    expect(telemetryCalls()).toHaveLength(1);
    expect(sent()).toHaveLength(3);
  });

  test("happy: sent at once when there are 20", () => {
    for (let i = 0; i < MAX_QUEUE; i++) track("password_reset_requested", {});
    expect(telemetryCalls()).toHaveLength(1);
    expect(sent()).toHaveLength(MAX_QUEUE);
  });

  test("failure: tries 3 more times after 1, 2 and 4 seconds, then gives up and reports it", async () => {
    global.fetch = jest.fn().mockRejectedValue(new TypeError("offline"));
    track("password_reset_requested", {});
    flush();
    for (const [wait, calls] of [[0, 1], [1_000, 2], [2_000, 3], [4_000, 4], [60_000, 4]]) {
      jest.advanceTimersByTime(wait);
      await settle();
      expect(telemetryCalls()).toHaveLength(calls);
    }
    const ids = new Set(sent().map((event) => event.eventId));
    expect(ids.size).toBe(1); // a retry keeps the id, so duplicates can be removed

    global.fetch = jest.fn().mockResolvedValue(reply(200));
    track("page_viewed", { route: "/", previous_route: null });
    flush();
    await settle();
    expect(ofType("telemetry_batch_dropped")[0].properties).toEqual({ events_lost: 1, reason: "network_error" });
  });

  test("lost events are also reported when the page closes before another batch works", async () => {
    const beacon = jest.fn().mockReturnValue(true);
    Object.defineProperty(navigator, "sendBeacon", { value: beacon, configurable: true });
    const stop = startTelemetry();
    global.fetch = jest.fn().mockResolvedValue(reply(503));
    track("password_reset_requested", {});
    flush();
    for (const wait of [0, 1_000, 2_000, 4_000]) {
      jest.advanceTimersByTime(wait);
      await settle();
    }
    window.dispatchEvent(new Event("pagehide"));
    expect(beacon).toHaveBeenCalledTimes(1); // the queue was empty, so this is the report
    window.dispatchEvent(new Event("pageshow"));
    stop();
  });

  test("hidden tab: the queue and the batches waiting for a retry leave with sendBeacon", async () => {
    const beacon = jest.fn().mockReturnValue(true);
    Object.defineProperty(navigator, "sendBeacon", { value: beacon, configurable: true });
    const stop = startTelemetry();
    global.fetch = jest.fn().mockResolvedValue(reply(500));
    track("password_reset_requested", {});
    flush();
    await settle();
    track("page_viewed", { route: "/", previous_route: null });

    Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true });
    document.dispatchEvent(new Event("visibilitychange"));
    expect(beacon).toHaveBeenCalledTimes(1);
    const [url, blob] = beacon.mock.calls[0];
    expect(url).toBe(ENDPOINT);
    expect(blob.type).toBe("application/json");
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      jest.useRealTimers();
      reader.readAsText(blob);
    });
    expect(JSON.parse(text).events.map((event: TelemetryEvent) => event.event_type)).toEqual(
      ["password_reset_requested", "page_viewed"]);
    Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true });
    stop();
  });
});

describe("clean values", () => {
  test("addresses lose ids and everything after the question mark", () => {
    expect(pathPattern("/users/42")).toBe("/users/{id}");
    expect(pathPattern("/api/incidents/7/status")).toBe("/api/incidents/{id}/status");
    expect(pathPattern("/reset-password?token=secret")).toBe("/reset-password");
    expect(pathPattern("/")).toBe("/");
  });

  test("errors never include their message", () => {
    trackError(new TypeError("Ana Pérez has no email ana@nexova.dev"), "error");
    const [event] = ofType("frontend_error_captured");
    expect(JSON.stringify(event)).not.toMatch(/Ana|nexova\.dev/);
    expect(event.properties).toMatchObject({ error_name: "TypeError", kind: "error" });
    expect(event.properties.fingerprint).toMatch(/^[0-9a-f]{12}$/);
  });

  test("the same error is sent at most 5 times a minute", () => {
    const error = new RangeError("again");
    for (let i = 0; i < 9; i++) trackError(error, "unhandled_rejection");
    expect(ofType("frontend_error_captured")).toHaveLength(5);
  });

  test("small helpers", () => {
    expect(uuid()).toMatch(UUID);
    expect(sessionId()).toBe(sessionId());
    expect(fingerprint("a")).not.toBe(fingerprint("b"));
    expect(percentChange(12.5, 15)).toBe(20);
    expect([underLimit("k", 1, 1000), underLimit("k", 1, 1000)]).toEqual([true, false]);
  });
});

describe("forms", () => {
  test("abandoned only if something changed and was not saved", () => {
    const form = createFormTracker("incident");
    form.left();
    form.changed(1);
    form.saved();
    form.left();
    expect(ofType("form_abandoned")).toHaveLength(0);

    form.changed(2);
    expect(hasUnsavedForm()).toBe(true);
    form.failed(["title"], "browser");
    jest.advanceTimersByTime(5_000);
    form.left();
    expect(hasUnsavedForm()).toBe(false);
    expect(ofType("form_abandoned")[0].properties).toEqual({ form: "incident", fields_completed: 2, seconds_open: 5, had_error: true });
    expect(ofType("form_validation_failed")[0].properties).toEqual({ form: "incident", fields: ["title"], error_source: "browser" });
  });
});

describe("login", () => {
  test("happy: sends the user's uuid and starts a new session", async () => {
    const before = sessionId();
    mockApi((url) => reply(200, url.endsWith("/auth/me") ? { uuid: USER } : { access_token: "tok" }));
    await login("ana@nexova.dev", "secret-pass-1");
    const [event] = ofType("user_login_succeeded");
    expect(event.userId).toBe(USER);
    expect(event.sessionId).not.toBe(before);
  });

  test.each([[401, "invalid_credentials"], [403, "account_disabled"], [422, "invalid_format"], [500, "server_error"]])(
    "failure: %i is %s, without the email or the password", async (status, reason) => {
      mockApi(() => reply(status, { detail: "no" }));
      await expect(login("ana@nexova.dev", "secret-pass-1")).rejects.toThrow();
      const [event] = ofType("user_login_failed");
      expect(event.properties.reason).toBe(reason);
      expect(event.userId).toBe("anonymous");
      expect(JSON.stringify(sent())).not.toMatch(/ana@|secret-pass/);
    });

  test("failure: a used reset link gives the reason, never the token", async () => {
    mockApi(() => reply(400, { detail: "This reset link has already been used. Request a new one." }));
    await expect(resetPassword("tok-secret", "new-password-1")).rejects.toThrow();
    expect(ofType("password_reset_failed")[0].properties).toEqual({ reason: "already_used" });
    expect(JSON.stringify(sent())).not.toContain("tok-secret");
  });
});

describe("inventory", () => {
  const hub: AssetSummary = {
    id: 4, name: "USB-C Hub", sku: "NXV-PER-002", category: "peripherals", office: "Miami",
    product_category: "onboarding_equipment", programme_id: "onboarding", minimum_stock: 5,
  };
  const base = { office: "miami", product_id: 4, product_category: "onboarding_equipment", programme_id: "onboarding", currency: "USD" };
  const exit = { asset_id: 4, quantity: 3, exit_type: "allocation" as const, assigned_to: "EMP-0042", office: "Miami" as const };
  const entry = { asset_id: 4, quantity: 10, supplier: "Office Depot", unit_cost: 12, office: "Miami" as const };
  beforeEach(() => setToken("tok"));

  test("entry, with an unusual cost over 10%", async () => {
    mockApi(() => reply(201, { id: 9, previous_unit_cost: 10 }));
    await createEntry(entry, hub);
    expect(ofType("inbound_order_created")[0].properties).toEqual({ ...base, quantity: 10, order_id: 9, unit_cost: 12 });
    expect(ofType("kit_cost_variance_detected")[0].properties).toMatchObject({ previous_unit_cost: 10, variance_pct: 20 });
  });

  test.each([11, 10.91, null])("entry at previous cost %p has no cost alert", async (previous) => {
    mockApi(() => reply(201, { id: 9, previous_unit_cost: previous }));
    await createEntry(entry, hub);
    expect(ofType("inbound_order_created")).toHaveLength(1);
    expect(ofType("kit_cost_variance_detected")).toHaveLength(0);
  });

  test.each([[4, 1], [5, 0], [1, 0]])("exit that leaves %i units fires %i alerts", async (left, alerts) => {
    mockApi((_, init) => reply(200, init.method === "POST" ? { id: 7 } : { ...hub, current_stock: left }));
    await createExit(exit, hub);
    await settle();
    expect(ofType("stock_threshold_triggered")).toHaveLength(alerts);
    const [created] = ofType("outbound_order_created");
    expect(created.properties).toEqual({ ...base, quantity: 3, order_id: 7, exit_type: "allocation" });
    expect(JSON.stringify(sent())).not.toContain("EMP-0042");
  });

  test("refused exit", async () => {
    mockApi((_, init) => (init.method === "POST" ? reply(400, { detail: "Insufficient stock" }) : reply(200, { ...hub, current_stock: 2 })));
    await expect(createExit(exit, hub, true)).rejects.toThrow("Insufficient stock");
    await settle();
    expect(ofType("outbound_order_rejected")[0].properties).toEqual({ ...base, quantity: 3, available: 2, warning_shown: true });
    expect(ofType("outbound_order_created")).toHaveLength(0);
  });

  test("assets that are not material send no inventory events", async () => {
    mockApi(() => reply(201, { id: 9, previous_unit_cost: 1 }));
    await createEntry(entry, { ...hub, product_category: null, programme_id: null });
    flush();
    expect(sent()).toEqual([]);
  });
});

describe("API calls", () => {
  beforeEach(() => setToken("tok"));

  test("a 5xx is recorded, with the headers that join it to the API log", async () => {
    mockApi(() => reply(503, { detail: "down" }));
    await expect(createExit({ asset_id: 1, quantity: 1, exit_type: "consumption", assigned_to: null, office: "Miami" },
      { id: 1 } as AssetSummary)).rejects.toThrow("down");
    const [event] = ofType("api_request_failed");
    expect(event.properties).toMatchObject({ endpoint: "/inventory/orders/outbound", method: "POST", status: 503 });
    const headers = (global.fetch as jest.Mock).mock.calls[0][1].headers;
    expect(headers.get("X-Request-ID")).toBe(event.requestId);
    expect(headers.get("X-Session-ID")).toBe(event.sessionId);
  });

  test("a sampled call records its time and the share", async () => {
    jest.spyOn(Math, "random").mockReturnValue(0.01);
    mockApi(() => reply(200, { id: 1 }));
    await createExit({ asset_id: 1, quantity: 1, exit_type: "consumption", assigned_to: null, office: "Miami" }, { id: 1 } as AssetSummary);
    expect(ofType("api_latency_recorded")[0].properties).toMatchObject({ status: 200, sample_rate: 0.1 });
  });
});
