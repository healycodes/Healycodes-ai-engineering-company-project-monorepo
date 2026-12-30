/** RFP tickets: the list, and the live notifications from GET /rfp/tickets/stream in services/api. */
import { ApiError, authFetch, authJson } from "./auth";

export type Department = "seleccion" | "capacitacion" | "soporte";

export interface RfpTicket {
  ticket_id: string; rfp_id: string; client_name: string; client_hq: "Spain" | "Miami";
  services_requested: Department[]; status: string; created_at: string;
}

const SERVICES: Record<Department, string> = {
  seleccion: "Talent selection", capacitacion: "Corporate training", soporte: "Customer support",
};
const STATUSES: Record<string, string> = {
  analyzing: "Analyzing", discarded: "Discarded", intake_complete: "Ready to read", drafting: "Writing the proposal",
  under_evaluation: "Under evaluation", needs_human_review: "Needs review", waiting_for_approval: "Waiting for approval", done: "Done",
};
export const serviceNames = (services: Department[]) => services.map((service) => SERVICES[service] ?? service).join(", ");
export const statusName = (status: string) => STATUSES[status] ?? status;

export const listTickets = (): Promise<RfpTicket[]> => authJson("/rfp/tickets?limit=20");

const number = (ticket: { ticket_id: string }) => Number(ticket.ticket_id.replace("tkt_", ""));

/** Adds tickets to a list, newest first. One that is already there is never added again. */
export function addTickets(list: RfpTicket[], more: RfpTicket[]): RfpTicket[] {
  const known = new Set(list.map((ticket) => ticket.ticket_id));
  const fresh = more.filter((ticket) => !known.has(ticket.ticket_id) && known.add(ticket.ticket_id));
  return fresh.length === 0 ? list : [...list, ...fresh].sort((a, b) => number(b) - number(a));
}

/* ------------------------------------------------------------------ the SSE format */

export interface ServerEvent { id: string; event: string; data: string }

/** Turns pieces of text into events. A piece can end in the middle of one, so the rest waits for the next. */
export function createParser(onEvent: (event: ServerEvent) => void): (text: string) => void {
  let rest = "";
  return (text) => {
    const blocks = (rest + text).split("\n\n");
    rest = blocks.pop()!;
    for (const block of blocks) {
      const event: ServerEvent = { id: "", event: "message", data: "" };
      const data: string[] = [];
      for (const line of block.split("\n")) {
        const colon = line.indexOf(":");
        if (colon <= 0) continue; // ": keep-alive" is a comment
        const field = line.slice(0, colon);
        const value = line.slice(colon + 1).replace(/^ /, "");
        if (field === "data") data.push(value);
        else if (field === "id" || field === "event") event[field] = value;
      }
      if (data.length > 0) onEvent({ ...event, data: data.join("\n") });
    }
  };
}

/* ------------------------------------------------------------------ the connection */

const FIRST_WAIT = 1_000;
const LONGEST_WAIT = 30_000;
/** The server writes every 15 s. After this long in silence, the connection is dead even if nobody said so. */
export const SILENCE = 40_000;
/** A connection has to last this long before the waits start again from the shortest. */
const STABLE = 5_000;

/** 1, 2, 4, 8, 16, 30, 30… seconds, up to 25% less by chance: so not everybody comes back at the same moment. */
export function waitBefore(attempt: number, random = Math.random): number {
  return Math.min(LONGEST_WAIT, FIRST_WAIT * 2 ** attempt) * (1 - random() * 0.25);
}

export type Connection = "connecting" | "live" | "reconnecting";

interface Follower {
  /** The last ticket known. The server starts with the ones after it. */
  lastId?: string;
  onTicket: (ticket: RfpTicket) => void;
  onConnection: (state: Connection) => void;
}

/**
 * Follows new tickets until the returned function is called.
 *
 * It uses fetch() and not EventSource, because EventSource can't send the Authorization header.
 */
export function followTickets({ lastId, onTicket, onConnection }: Follower): () => void {
  let stopped = false;
  let current: AbortController | null = null;
  let hurry: (() => void) | null = null;

  const receive = createParser(({ id, event, data }) => {
    if (event !== "rfp_ticket_created") return; // another kind of notification
    if (id) lastId = id;
    onTicket(JSON.parse(data) as RfpTicket);
  });

  async function connect(): Promise<void> {
    const controller = (current = new AbortController());
    let timer: ReturnType<typeof setTimeout> | undefined;
    const alive = () => {
      clearTimeout(timer);
      timer = setTimeout(() => controller.abort(), SILENCE);
    };
    try {
      alive();
      const headers: Record<string, string> = { Accept: "text/event-stream" };
      if (lastId) headers["Last-Event-ID"] = lastId;
      const response = await authFetch("/rfp/tickets/stream", { headers, signal: controller.signal, cache: "no-store" });
      if (!response.ok || !response.body) throw new ApiError("No live notifications", response.status);
      onConnection("live");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      for (;;) {
        const { done, value } = await reader.read();
        if (done || stopped) return;
        alive();
        receive(decoder.decode(value, { stream: true }));
      }
    } finally {
      clearTimeout(timer);
      controller.abort();
    }
  }

  async function run() {
    let attempt = 0;
    while (!stopped) {
      const started = Date.now();
      try {
        await connect();
      } catch (error) {
        // authFetch is already going to the login page.
        if (error instanceof ApiError && error.status === 401) return;
      }
      if (stopped) return;
      if (Date.now() - started > STABLE) attempt = 0;
      onConnection("reconnecting");
      await new Promise<void>((resolve) => {
        const timer = setTimeout(resolve, waitBefore(attempt++));
        hurry = () => { clearTimeout(timer); resolve(); };
      });
    }
  }

  // The network is back: no need to wait for the next attempt.
  const online = () => hurry?.();
  window.addEventListener("online", online);
  onConnection("connecting");
  void run();
  return () => {
    stopped = true;
    window.removeEventListener("online", online);
    current?.abort();
    hurry?.();
  };
}
