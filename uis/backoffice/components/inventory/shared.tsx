"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { assetLabel, listAssets, type Asset } from "@/lib/inventory";

const input =
  "mt-1 block w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900 shadow-sm focus:outline-none focus:ring-2 disabled:bg-slate-50 disabled:text-slate-400";

export const inputClass = (error?: string) =>
  `${input} ${error ? "border-rose-400 focus:border-rose-500 focus:ring-rose-200" : "border-slate-300 focus:border-indigo-500 focus:ring-indigo-200"}`;

const tabs = [
  { href: "/inventory/products", label: "Assets" },
  { href: "/inventory/orders/inbound", label: "Register entry" },
  { href: "/inventory/orders/outbound", label: "Register exit" },
  { href: "/inventory/orders", label: "Order history" },
];

export function InventoryTabs() {
  const pathname = usePathname();
  return (
    <nav aria-label="Inventory" className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200">
      {tabs.map((tab) => {
        const active = pathname === tab.href;
        return (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={active ? "page" : undefined}
            className={`-mb-px shrink-0 border-b-2 px-3 py-2 text-sm font-medium ${
              active ? "border-indigo-600 text-indigo-700" : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}

/** Loads something from the API and keeps the error message if it fails. */
export function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const result = await load();
      setData(result);
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  }, [load]);

  useEffect(() => {
    // State is only set after the request finishes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
  }, [reload]);

  return { data, error, reload };
}

export const useAssets = () => useLoad(listAssets);

export function ErrorBox({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
      <span>{children}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className="shrink-0 rounded-lg bg-white px-3 py-1.5 font-medium ring-1 ring-rose-200 hover:bg-rose-100">
          Retry
        </button>
      )}
    </div>
  );
}

export function SuccessBox({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
      {children}
    </div>
  );
}

export function LoadingRows({ label }: { label: string }) {
  return (
    <div className="space-y-2" aria-busy="true" aria-label={label}>
      {[0, 1, 2, 3].map((row) => <div key={row} className="h-14 animate-pulse rounded-xl bg-slate-200/60" />)}
    </div>
  );
}

export function Field({ id, label, error, children }: { id: string; label: string; error?: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        {label} <span className="text-rose-500">*</span>
      </label>
      {children}
      {error && <p id={`${id}-error`} role="alert" className="mt-1 text-xs text-rose-600">{error}</p>}
    </div>
  );
}

export function AssetSelect({ assets, value, error, onChange }: {
  assets: Asset[] | null; value: string; error?: string; onChange: (asset: Asset | undefined) => void;
}) {
  return (
    <select
      id="asset_id"
      value={assets ? value : ""}
      disabled={!assets}
      onChange={(e) => onChange(assets?.find((asset) => String(asset.id) === e.target.value))}
      aria-invalid={!!error}
      aria-describedby={error ? "asset_id-error" : undefined}
      className={inputClass(error)}
    >
      <option value="">{assets ? "Choose an asset…" : "Loading assets…"}</option>
      {assets?.map((asset) => <option key={asset.id} value={asset.id}>{assetLabel(asset)}</option>)}
    </select>
  );
}

export function SubmitButton({ busy, children }: { busy: boolean; children: ReactNode }) {
  return (
    <button
      type="submit"
      disabled={busy}
      className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-60"
    >
      {busy ? "Saving…" : children}
    </button>
  );
}
