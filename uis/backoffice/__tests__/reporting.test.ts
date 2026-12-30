/** lib/reporting.ts: the weeks, the names and the totals of the weekly report. */
import { setToken } from "@/lib/auth";
import {
  addWeeks, amount, getWeeklyReport, KPIS, lastClosedWeek, officeKpi, programmeName, staleMessage, weekLabel, type Entry,
} from "@/lib/reporting";

const entry = (changes: Partial<Entry> = {}): Entry => ({
  office: "valencia", programme_id: "b2b-sales", total_material_cost: 0.1, kits_delivered_count: 2,
  shortage_events_count: 0, cost_variance_events_count: 1, currency: "EUR", ...changes,
});
const answer = (status: number, body: unknown) => {
  global.fetch = jest.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body });
};
beforeEach(() => setToken("token"));

test("the four KPIs have the names of the BRIEFING", () => {
  expect(KPIS.map((kpi) => kpi.name)).toEqual([
    "Material Cost per Office/Programme", "Kits Delivered", "Shortage Frequency", "Cost Variance Frequency"]);
});

describe("weeks", () => {
  test("happy: the last closed week, on any day", () => {
    expect(lastClosedWeek(new Date("2026-12-30T12:00:00Z"))).toBe("2026-12-21");
    expect(lastClosedWeek(new Date("2027-01-03T23:59:59Z"))).toBe("2026-12-21"); // Sunday
    expect(lastClosedWeek(new Date("2027-01-04T00:00:00Z"))).toBe("2026-12-28"); // Monday
  });

  test("happy: moving and naming weeks across the year", () => {
    expect(addWeeks("2026-12-28", 1)).toBe("2027-01-04");
    expect(weekLabel("2026-12-28")).toBe("Monday 28 December 2026 to Sunday 3 January 2027");
  });
});

describe("officeKpi", () => {
  test("happy: one office, highest first, exact money", () => {
    const entries = [entry(), entry({ programme_id: "onboarding", total_material_cost: 0.2 }), entry({ office: "miami", total_material_cost: 99 })];
    expect(officeKpi(entries, "valencia", "total_material_cost")).toEqual({
      rows: [{ programme: "Onboarding", value: 0.2 }, { programme: "B2B sales", value: 0.1 }], total: 0.3 });
  });

  test("edge: an office without activity", () => {
    expect(officeKpi([entry()], "miami", "kits_delivered_count")).toEqual({ rows: [], total: 0 });
  });
});

test("names and amounts are readable", () => {
  expect([programmeName("b2b-sales"), programmeName("basic-leadership")]).toEqual(["B2B sales", "Basic leadership"]);
  expect(amount(1240.5, "total_material_cost", "EUR")).toBe("€1,240.50");
  expect(amount(1240.5, "total_material_cost", "USD")).toBe("$1,240.50");
  expect(amount(1200, "kits_delivered_count", "EUR")).toBe("1,200");
});

describe("getWeeklyReport", () => {
  test("happy: asks for a week, or for the most recent one", async () => {
    answer(200, { week_start: "2026-12-21", entries: [] });
    await getWeeklyReport("2026-12-21");
    await getWeeklyReport(null);
    const urls = (global.fetch as jest.Mock).mock.calls.map(([url]) => String(url)).filter((url) => url.includes("/reporting/"));
    expect(urls[0]).toMatch(/\/reporting\/weekly-office-program-performance\?week_start=2026-12-21$/);
    expect(urls[1]).toMatch(/\/reporting\/weekly-office-program-performance$/);
  });

  test("edge: a week never calculated is null, not an empty week", async () => {
    answer(404, { detail: "That week has not been calculated yet." });
    expect(await getWeeklyReport("2026-01-05")).toBeNull();
  });

  test("failure: any other problem reaches the page", async () => {
    answer(503, { detail: "The reports are not available right now." });
    await expect(getWeeklyReport(null)).rejects.toThrow("The reports are not available right now.");
  });
});

test("an old report says so, instead of looking like last week's", () => {
  const now = new Date("2026-12-30T12:00:00Z");
  expect(staleMessage({ week_start: "2026-12-21", entries: [] }, now)).toBeNull();
  expect(staleMessage({ week_start: "2026-12-07", entries: [] }, now)).toMatch(/isn't ready yet.*7 December 2026/);
});
