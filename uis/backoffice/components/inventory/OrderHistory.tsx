"use client";

import { Badge } from "@/components/ui/Badge";
import { EXIT_TYPE_LABELS, listCreators, listOrders, type Order } from "@/lib/inventory";
import { ErrorBox, LoadingRows, useLoad } from "./shared";

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

function detail(order: Order): string {
  if (order.order_type === "inbound") return `From ${order.supplier}`;
  return order.assigned_to ? `${EXIT_TYPE_LABELS[order.exit_type]} to ${order.assigned_to}` : EXIT_TYPE_LABELS[order.exit_type];
}

export function OrderHistory() {
  const { data: orders, error, reload } = useLoad(listOrders);
  // Only adds the email. If it fails, the list still shows each user_uuid.
  const { data: creators } = useLoad(listCreators);

  if (error) return <ErrorBox onRetry={reload}>Couldn&apos;t load the orders. {error}</ErrorBox>;
  if (!orders) return <LoadingRows label="Loading orders" />;
  if (orders.length === 0) {
    return <p className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">No entries or exits yet.</p>;
  }

  return (
    <div className="relative overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500">
          <tr>
            <th scope="col" className="px-4 py-3 font-medium">Type</th>
            <th scope="col" className="px-4 py-3 font-medium">Asset</th>
            <th scope="col" className="px-4 py-3 text-right font-medium">Quantity</th>
            <th scope="col" className="px-4 py-3 font-medium">Office</th>
            <th scope="col" className="px-4 py-3 font-medium">Detail</th>
            <th scope="col" className="px-4 py-3 font-medium">Created</th>
            <th scope="col" className="px-4 py-3 font-medium">Created by (user_uuid)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {orders.map((order) => {
            const entry = order.order_type === "inbound";
            return (
              <tr key={`${order.order_type}-${order.id}`}>
                <td className="px-4 py-3 whitespace-nowrap"><Badge tone={entry ? "green" : "indigo"}>{entry ? "↓ Entry" : "↑ Exit"}</Badge></td>
                <td className="px-4 py-3">
                  <span className="block font-medium text-slate-900">{order.asset.name}</span>
                  <span className="font-mono text-xs text-slate-500">{order.asset.sku}</span>
                </td>
                <td className={`px-4 py-3 text-right font-semibold tabular-nums ${entry ? "text-emerald-700" : "text-indigo-700"}`}>
                  {entry ? "+" : "−"}{order.quantity}
                </td>
                <td className="px-4 py-3 text-slate-600">{order.office}</td>
                <td className="px-4 py-3 text-slate-600">{detail(order)}</td>
                <td className="px-4 py-3 whitespace-nowrap text-slate-600">{when(order.created_at)}</td>
                <td className="px-4 py-3">
                  {creators?.[order.user_uuid] && <span className="block text-slate-700">{creators[order.user_uuid]}</span>}
                  <span className="font-mono text-[11px] text-slate-500">{order.user_uuid}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
