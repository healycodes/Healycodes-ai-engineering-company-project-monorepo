/** lib/telemetryReport.ts: the period sent to the API and the numbers prepared for the charts. */
import { setToken } from "@/lib/auth";
import { daysIn, daysProblem, getReport, milliseconds, percent, roundUp, sumBy } from "@/lib/telemetryReport";

const calls = () => (global.fetch as jest.Mock).mock.calls.map(([url]) => String(url)).filter((url) => url.includes("/telemetry/report"));

beforeEach(() => {
  setToken("token");
  global.fetch = jest.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ period: {}, metrics: {} }) });
});

describe("getReport", () => {
  test("happy: without days the API chooses the last 7", async () => {
    await getReport(null);
    expect(calls()[0]).toMatch(/\/telemetry\/report$/);
  });

  test("happy: the last day is included, and the token is sent", async () => {
    await getReport({ from: "2026-12-28", to: "2026-12-31" });
    const params = new URL(calls()[0], "http://localhost").searchParams;
    expect(params.get("start_date")).toBe("2026-12-28T00:00:00Z");
    expect(params.get("end_date")).toBe("2027-01-01T00:00:00.000Z");
    const headers = new Headers((global.fetch as jest.Mock).mock.calls[0][1].headers);
    expect(headers.get("Authorization")).toBe("Bearer token");
  });

  test("failure: the API's message reaches the page", async () => {
    global.fetch = jest.fn().mockResolvedValue({ ok: false, status: 503, json: async () => ({ detail: "Not available." }) });
    await expect(getReport(null)).rejects.toThrow("Not available.");
  });
});

describe("daysProblem", () => {
  test("happy: one day or several", () => {
    expect(daysProblem({ from: "2026-12-30", to: "2026-12-30" })).toBeNull();
    expect(daysProblem({ from: "2026-12-28", to: "2026-12-30" })).toBeNull();
  });

  test("failure: a missing day or the wrong order", () => {
    expect(daysProblem({ from: "", to: "2026-12-30" })).toBe("Choose both days.");
    expect(daysProblem({ from: "2026-12-31", to: "2026-12-30" })).toMatch(/before/);
  });
});

describe("daysIn", () => {
  test("happy: whole days, without the end", () => {
    expect(daysIn({ from: "2026-12-30T00:00:00+00:00", to: "2027-01-01T00:00:00+00:00" })).toEqual(["2026-12-30", "2026-12-31"]);
  });

  test("edge: the last 7 days from now touch 8 calendar days", () => {
    const days = daysIn({ from: "2026-12-23T15:00:00.5+00:00", to: "2026-12-30T15:00:00.5+00:00" });
    expect([days.length, days[0], days[7]]).toEqual([8, "2026-12-23", "2026-12-30"]);
  });
});

test("sumBy adds the rows of each key", () => {
  const rows = [{ day: "a", n: 2 }, { day: "b", n: 1 }, { day: "a", n: 3 }];
  expect([...sumBy(rows, (r) => r.day, (r) => r.n)]).toEqual([["a", 5], ["b", 1]]);
});

test("the axis ends in a round number", () => {
  expect([79, 100, 0.106, 0.3, 1, 3, 0].map(roundUp)).toEqual([100, 100, 0.2, 0.5, 1, 5, 1]);
});

test("numbers are easy to read", () => {
  expect([percent(0.3333), percent(1), percent(0), milliseconds(1234.5)]).toEqual(["33.3%", "100%", "0%", "1,235 ms"]);
});
