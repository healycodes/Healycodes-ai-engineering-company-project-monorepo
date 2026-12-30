/** lib/rfp.ts: the SSE format, the list without repeats, and reconnecting without losing tickets. */
import { TextDecoder, TextEncoder } from "node:util";
import { setToken } from "@/lib/auth";
import { addTickets, createParser, followTickets, serviceNames, SILENCE, statusName, waitBefore, type RfpTicket, type ServerEvent } from "@/lib/rfp";

Object.assign(global, { TextDecoder });

const ticket = (n: number): RfpTicket => ({
  ticket_id: `tkt_${String(n).padStart(4, "0")}`, rfp_id: `rfp_${n}`, client_name: "NubeSoft", client_hq: "Miami",
  services_requested: ["soporte"], status: "analyzing", created_at: "2026-07-24T14:32:00Z",
});
const wire = (n: number, event = "rfp_ticket_created") => `id: ${ticket(n).ticket_id}\nevent: ${event}\ndata: ${JSON.stringify(ticket(n))}\n\n`;

describe("createParser", () => {
  const parse = (...pieces: string[]) => {
    const events: ServerEvent[] = [];
    const receive = createParser((event) => events.push(event));
    pieces.forEach(receive);
    return events;
  };

  test("happy: name, id and data", () => {
    expect(parse(wire(1))).toEqual([{ id: "tkt_0001", event: "rfp_ticket_created", data: JSON.stringify(ticket(1)) }]);
  });

  test("edge: an event cut in many pieces, and two in one piece", () => {
    expect(parse(...wire(1))).toHaveLength(1); // one letter at a time
    expect(parse(wire(1) + wire(2)).map((event) => event.id)).toEqual(["tkt_0001", "tkt_0002"]);
  });

  test("edge: keep-alive comments are not events", () => {
    expect(parse(": connected\n\n", ": keep-alive\n\n")).toEqual([]);
  });
});

test("addTickets: newest first and never twice", () => {
  const list = addTickets([ticket(2), ticket(1)], [ticket(3), ticket(2), ticket(3)]);
  expect(list.map((row) => row.ticket_id)).toEqual(["tkt_0003", "tkt_0002", "tkt_0001"]);
  expect(addTickets(list, [ticket(1)])).toBe(list);
});

test("waitBefore: doubles up to 30 seconds, with up to 25% less", () => {
  expect([0, 1, 2, 3, 4, 5, 20].map((n) => waitBefore(n, () => 0) / 1000)).toEqual([1, 2, 4, 8, 16, 30, 30]);
  expect(waitBefore(2, () => 1)).toBe(3000);
});

test("names are readable", () => {
  expect(serviceNames(["seleccion", "soporte"])).toBe("Talent selection, Customer support");
  expect([statusName("analyzing"), statusName("something_new")]).toEqual(["Analyzing", "something_new"]);
});

describe("followTickets", () => {
  let calls: RequestInit[];
  let connections: ReturnType<typeof open>[];
  let stop: () => void;

  /** One connection that the test controls: send text, end it, or leave it silent. */
  function open(signal: AbortSignal) {
    const queue: ({ done: boolean; value?: Uint8Array })[] = [];
    let wake = () => {};
    let failed = false;
    signal.addEventListener("abort", () => { failed = true; wake(); });
    return {
      send: (text: string) => { queue.push({ done: false, value: new TextEncoder().encode(text) }); wake(); },
      end: () => { queue.push({ done: true }); wake(); },
      response: { ok: true, status: 200, body: { getReader: () => ({ read: async () => {
        while (queue.length === 0 && !failed) await new Promise<void>((resolve) => { wake = resolve; });
        if (failed) throw new Error("aborted");
        return queue.shift()!;
      } }) } },
    };
  }

  const start = (lastId?: string) => {
    const seen: string[] = [];
    const states: string[] = [];
    stop = followTickets({ lastId, onTicket: (t) => seen.push(t.ticket_id), onConnection: (s) => states.push(s) });
    return { seen, states };
  };
  const settle = () => jest.advanceTimersByTimeAsync(0);

  beforeEach(() => {
    jest.useFakeTimers();
    jest.spyOn(Math, "random").mockReturnValue(0);
    setToken("the-token");
    calls = [];
    connections = [];
    global.fetch = jest.fn(async (_url, init) => {
      calls.push(init);
      const connection = open(init.signal);
      connections.push(connection);
      return connection.response;
    }) as jest.Mock;
  });
  afterEach(() => { stop(); jest.useRealTimers(); jest.restoreAllMocks(); });

  const lastEventId = (call: number) => new Headers(calls[call].headers).get("Last-Event-ID");

  test("happy: sends the session and gives each ticket", async () => {
    const { seen, states } = start("tkt_0001");
    await settle();
    connections[0].send(": connected\n\n" + wire(2));
    await settle();
    expect(new Headers(calls[0].headers).get("Authorization")).toBe("Bearer the-token");
    expect(lastEventId(0)).toBe("tkt_0001");
    expect(seen).toEqual(["tkt_0002"]);
    expect(states).toEqual(["connecting", "live"]);
  });

  test("edge: other kinds of event are ignored", async () => {
    const { seen } = start();
    await settle();
    connections[0].send(wire(2, "kpi_threshold_alert"));
    await settle();
    expect(seen).toEqual([]);
  });

  test("failure: a dropped connection comes back asking for what came after the last ticket", async () => {
    const { seen, states } = start("tkt_0001");
    await settle();
    connections[0].send(wire(2));
    await settle();
    connections[0].end();
    await settle();
    expect(states.at(-1)).toBe("reconnecting");
    expect(calls).toHaveLength(1);
    await jest.advanceTimersByTimeAsync(1000);
    expect(lastEventId(1)).toBe("tkt_0002");
    connections[1].send(wire(3));
    await settle();
    expect(seen).toEqual(["tkt_0002", "tkt_0003"]);
    expect(states.at(-1)).toBe("live");
  });

  test("failure: while the server is down, it waits longer each time", async () => {
    global.fetch = jest.fn().mockRejectedValue(new Error("down"));
    start();
    const attempts: number[] = [];
    for (let second = 0; second <= 40; second++) {
      attempts.push((global.fetch as jest.Mock).mock.calls.length);
      await jest.advanceTimersByTimeAsync(1000);
    }
    // First try at 0 s. Then after 1, 2, 4, 8 and 16 more: at 1, 3, 7, 15 and 31 s.
    expect([0.5, 2, 6, 14, 30, 40].map((s) => attempts[Math.ceil(s)])).toEqual([2, 2, 3, 4, 5, 6]);
  });

  test("failure: a silent connection is replaced", async () => {
    start();
    await settle();
    await jest.advanceTimersByTimeAsync(SILENCE + 1000);
    expect(calls).toHaveLength(2);
  });

  test("edge: when the network comes back it does not wait", async () => {
    start();
    await settle();
    connections[0].end();
    await settle();
    window.dispatchEvent(new Event("online"));
    await settle();
    expect(calls).toHaveLength(2);
  });

  test("edge: after stopping, nothing else is asked", async () => {
    start();
    await settle();
    stop();
    await jest.advanceTimersByTimeAsync(120_000);
    expect(calls).toHaveLength(1);
  });
});
