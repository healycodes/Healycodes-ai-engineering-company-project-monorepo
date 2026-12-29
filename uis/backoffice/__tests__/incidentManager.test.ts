/** lib/incidentManager.ts: lifecycle rules and request building for the incident manager. */
import { BRANCHES, BRANCH_LABELS, NEXT_STATUSES, STATUSES, changeStatus, listIncidents } from "@/lib/incidentManager";
import { setToken } from "@/lib/auth";

const ok = (body: unknown) => ({ ok: true, status: 200, json: async () => body }) as Response;

beforeEach(() => {
  window.localStorage.clear();
  setToken("tok");
  global.fetch = jest.fn().mockResolvedValue(ok([]));
});

describe("NEXT_STATUSES (same lifecycle as the API)", () => {
  test("happy: open can start or be discarded", () => {
    expect(NEXT_STATUSES.open).toEqual(["in_progress", "discarded"]);
    expect(NEXT_STATUSES.in_progress).toEqual(["resolved", "discarded"]);
  });

  test("failure: resolved and discarded can't move", () => {
    expect(NEXT_STATUSES.resolved).toEqual([]);
    expect(NEXT_STATUSES.discarded).toEqual([]);
  });

  test("edge: every status has an entry", () => {
    expect(Object.keys(NEXT_STATUSES).sort()).toEqual([...STATUSES].sort());
  });
});

describe("branch labels", () => {
  test("happy: every branch has the BRIEFING's office name", () => {
    expect(BRANCHES.map((b) => BRANCH_LABELS[b])).toEqual([
      "Central — Valencia HQ", "Valencia — Operations", "Miami Office", "Remote (no fixed office)",
    ]);
  });
});

describe("listIncidents", () => {
  test("happy: filters become query parameters", async () => {
    await listIncidents({ status: "open", branch: "miami_office" });
    expect((global.fetch as jest.Mock).mock.calls[0][0]).toMatch(/\/api\/incidents\?status=open&branch=miami_office$/);
  });

  test("edge: empty filters are left out", async () => {
    await listIncidents({ status: "", origin: "", branch: "" });
    expect((global.fetch as jest.Mock).mock.calls[0][0]).toMatch(/\/api\/incidents$/);
  });

  test("failure: a refused status change is raised to the caller", async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: false, status: 400,
      json: async () => ({ detail: { message: "Cannot move", errors: [{ field: "status", message: "Cannot move" }] } }),
    });
    await expect(changeStatus(1, "resolved")).rejects.toThrow("Cannot move");
  });
});
