/** lib/suppliers.ts: renewal dates and category labels. */
import { setToken } from "@/lib/auth";
import { categoryLabel, daysUntil, listSuppliers, updateRate } from "@/lib/suppliers";

describe("daysUntil (contract renewal)", () => {
  const today = new Date(2026, 11, 29, 15, 30); // 29 Dec 2026, afternoon

  test("happy: counts whole days to a future date", () => {
    expect(daysUntil("2027-01-28", today)).toBe(30);
  });

  test("edge: today is 0 whatever the time of day, past dates are negative", () => {
    expect(daysUntil("2026-12-29", today)).toBe(0);
    expect(daysUntil("2026-12-19", today)).toBe(-10);
  });

  test("failure: no date means no countdown", () => {
    expect(daysUntil(null, today)).toBeNull();
    expect(daysUntil("", today)).toBeNull();
  });
});

describe("categoryLabel", () => {
  test("happy: known categories get a readable label", () => {
    expect(categoryLabel("ats_software")).toBe("ATS software");
  });

  test("failure: an unknown category is shown as it came, never blank", () => {
    expect(categoryLabel("new_category")).toBe("new_category");
  });
});

describe("supplier requests", () => {
  beforeEach(() => {
    window.localStorage.clear();
    setToken("tok");
  });

  test("happy: filters become query parameters", async () => {
    global.fetch = jest.fn().mockResolvedValue({ ok: true, status: 200, json: async () => [] });
    await listSuppliers({ country: "Spain", category: "ats_software" });
    expect((global.fetch as jest.Mock).mock.calls[0][0]).toMatch(/\/suppliers\?country=Spain&category=ats_software$/);
  });

  test("failure: field errors are joined into one readable message", async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: false, status: 422,
      json: async () => ({ detail: [{ loc: ["body", "monthly_rate"], msg: "Input should be greater than 0" }] }),
    });
    await expect(updateRate(1, -5)).rejects.toThrow("monthly_rate: Input should be greater than 0");
  });

  test("failure: a server error without JSON still explains itself", async () => {
    global.fetch = jest.fn().mockResolvedValue({ ok: false, status: 500, json: async () => { throw new Error("html"); } });
    await expect(listSuppliers({})).rejects.toThrow("The server answered 500.");
  });
});
