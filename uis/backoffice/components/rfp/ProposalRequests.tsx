"use client";

import { useCallback, useEffect, useState } from "react";
import { ErrorBox, LoadingRows } from "@/components/inventory/shared";
import { Badge } from "@/components/ui/Badge";
import { addTickets, followTickets, listTickets, serviceNames, statusName, type Connection, type RfpTicket } from "@/lib/rfp";

const SHOWN = 5;
const when = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const connectionText: Record<Connection, { text: string; dot: string }> = {
  connecting: { text: "Connecting…", dot: "bg-slate-400" },
  live: { text: "Live", dot: "bg-emerald-500" },
  reconnecting: { text: "Connection lost. Trying again…", dot: "bg-amber-500" },
};

/** The proposal requests of the clients. New ones appear by themselves, without reloading the page. */
export function ProposalRequests() {
  const [tickets, setTickets] = useState<RfpTicket[] | null>(null);
  const [fresh, setFresh] = useState<RfpTicket[]>([]);
  const [connection, setConnection] = useState<Connection>("connecting");
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    let stop = () => {};
    listTickets().then((list) => {
      if (!active) return;
      setTickets(list);
      setError(null);
      // From the last one on the list, so nothing is lost between loading it and connecting.
      stop = followTickets({
        lastId: list[0]?.ticket_id ?? "tkt_0",
        onConnection: setConnection,
        onTicket: (ticket) => {
          setTickets((now) => addTickets(now ?? [], [ticket]));
          setFresh((now) => addTickets(now, [ticket]));
        },
      });
    }).catch((problem: Error) => active && setError(problem.message));
    return () => { active = false; stop(); };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const isNew = new Set(fresh.map((ticket) => ticket.ticket_id));
  const { text, dot } = connectionText[connection];

  return (
    <section aria-labelledby="rfp-title" className="mb-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <header className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="rfp-title" className="text-sm font-semibold text-slate-900">Proposal requests from clients</h2>
        {tickets && (
          <p role="status" className="flex items-center gap-2 text-xs text-slate-600">
            <span aria-hidden className={`h-2 w-2 rounded-full ${dot}`} />{text}
          </p>
        )}
      </header>

      <div role="alert">
        {fresh.length > 0 && (
          <div data-testid="rfp-notification" className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg bg-indigo-600 px-4 py-3 text-white">
            <p className="text-sm">
              <strong className="font-semibold">
                {fresh.length === 1 ? `New proposal request from ${fresh[0].client_name}` : `${fresh.length} new proposal requests`}
              </strong>{" "}
              {fresh.length === 1 ? `for ${serviceNames(fresh[0].services_requested)}. It needs processing.` : "need processing."}
            </p>
            <button type="button" onClick={() => setFresh([])} className="rounded-lg px-3 py-1.5 text-sm font-medium ring-1 ring-white/60 hover:bg-indigo-500">
              Mark as seen
            </button>
          </div>
        )}
      </div>

      {error ? (
        <ErrorBox onRetry={retry}>Couldn&apos;t load the proposal requests. {error}</ErrorBox>
      ) : !tickets ? (
        <LoadingRows label="Loading the proposal requests" />
      ) : tickets.length === 0 ? (
        <p className="py-4 text-sm text-slate-500">No requests yet. The next one will appear here by itself.</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {tickets.slice(0, Math.max(SHOWN, fresh.length)).map((ticket) => (
            <li key={ticket.ticket_id} data-testid="rfp-ticket" className={`flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3 text-sm ${isNew.has(ticket.ticket_id) ? "-mx-2 rounded-lg bg-indigo-50 px-2" : ""}`}>
              <span className="min-w-0">
                <span className="font-medium text-slate-900">{ticket.client_name}</span>{" "}
                {isNew.has(ticket.ticket_id) && <Badge tone="indigo">New</Badge>}
                <span className="block text-xs text-slate-500">
                  {ticket.ticket_id} · {ticket.client_hq} · {serviceNames(ticket.services_requested)}
                </span>
              </span>
              <span className="flex items-center gap-3">
                <time dateTime={ticket.created_at} className="text-xs tabular-nums text-slate-500">{when.format(new Date(ticket.created_at))}</time>
                <Badge tone="amber">{statusName(ticket.status)}</Badge>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
