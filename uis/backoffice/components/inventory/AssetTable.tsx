"use client";

import Link from "next/link";
import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { CATEGORY_LABELS, OFFICES, stockLevel, type Office, type StockLevel } from "@/lib/inventory";
import { ErrorBox, LoadingRows, useAssets } from "./shared";

const LEVELS: Record<StockLevel, { label: string; tone: "green" | "amber" | "red"; number: string }> = {
  healthy: { label: "Healthy", tone: "green", number: "text-slate-900" },
  low: { label: "Low", tone: "amber", number: "text-amber-700" },
  out: { label: "Out of stock", tone: "red", number: "text-rose-700" },
};

const action = "rounded-lg px-2.5 py-1.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap";

export function AssetTable() {
  const { data: assets, error, reload } = useAssets();
  const [office, setOffice] = useState<Office | "">("");

  if (error) return <ErrorBox onRetry={reload}>Couldn&apos;t load the assets. {error}</ErrorBox>;
  if (!assets) return <LoadingRows label="Loading assets" />;

  const shown = assets.filter((asset) => !office || asset.office === office);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="text-xs font-medium text-slate-600">
          Office
          <select
            value={office}
            onChange={(e) => setOffice(e.target.value as Office | "")}
            className="mt-1 block w-44 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm"
          >
            <option value="">Both offices</option>
            {OFFICES.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
        </label>
        <p className="text-xs text-slate-500">
          Low means below the minimum stock of that asset.
        </p>
      </div>

      {shown.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          There are no assets here yet.
        </p>
      ) : (
        <div className="relative overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500">
              <tr>
                {["Name", "SKU", "Category", "Office"].map((title) => (
                  <th key={title} scope="col" className="px-4 py-3 font-medium">{title}</th>
                ))}
                <th scope="col" className="px-4 py-3 text-right font-medium">Current stock</th>
                <th scope="col" className="px-4 py-3 text-right font-medium">Minimum</th>
                <th scope="col" className="px-4 py-3 font-medium">Level</th>
                <th scope="col" className="px-4 py-3 font-medium"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((asset) => {
                const level = LEVELS[stockLevel(asset)];
                return (
                  <tr key={asset.id}>
                    <th scope="row" className="px-4 py-3 font-medium text-slate-900">{asset.name}</th>
                    <td className="px-4 py-3 font-mono text-xs whitespace-nowrap text-slate-600">{asset.sku}</td>
                    <td className="px-4 py-3 text-slate-600">{CATEGORY_LABELS[asset.category]}</td>
                    <td className="px-4 py-3 text-slate-600">{asset.office}</td>
                    <td className={`px-4 py-3 text-right text-base font-semibold tabular-nums ${level.number}`}>{asset.current_stock}</td>
                    <td className="px-4 py-3 text-right tabular-nums text-slate-500">{asset.minimum_stock}</td>
                    <td className="px-4 py-3 whitespace-nowrap"><Badge tone={level.tone}>{level.label}</Badge></td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-2">
                        <Link
                          href={`/inventory/orders/inbound?asset=${asset.id}`}
                          aria-label={`Register entry for ${asset.name}, ${asset.sku}`}
                          className={`${action} text-emerald-700 ring-emerald-600/30 hover:bg-emerald-50`}
                        >
                          Register entry
                        </Link>
                        <Link
                          href={`/inventory/orders/outbound?asset=${asset.id}`}
                          aria-label={`Register exit for ${asset.name}, ${asset.sku}`}
                          className={`${action} text-indigo-700 ring-indigo-600/30 hover:bg-indigo-50`}
                        >
                          Register exit
                        </Link>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
