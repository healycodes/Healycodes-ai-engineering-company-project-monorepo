"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useFormTelemetry } from "@/components/telemetry/useFormTelemetry";
import type { ApiError } from "@/lib/auth";
import {
  EXIT_TYPES,
  EXIT_TYPE_LABELS,
  OFFICES,
  checkExit,
  createExit,
  getAsset,
  overStockWarning,
  type ExitFields,
  type ExitType,
  type FieldErrors,
  type Office,
} from "@/lib/inventory";
import { AssetSelect, ErrorBox, Field, SubmitButton, SuccessBox, inputClass, useAssets } from "./shared";

const EMPTY: ExitFields = { asset_id: "", quantity: "", exit_type: "", assigned_to: "", office: "" };

/** The stock of the chosen asset, asked again every time the choice changes. */
function useStock(assetId: string) {
  const [result, setResult] = useState<{ key: string; stock: number | null; error: string | null } | null>(null);
  const [round, setRound] = useState(0);
  const refresh = useCallback(() => setRound((n) => n + 1), []);
  const key = `${assetId}:${round}`; // a new round makes the previous stock out of date

  useEffect(() => {
    if (!assetId) return;
    let current = true; // ignores a slow answer for an asset that is no longer chosen
    getAsset(Number(assetId)).then(
      (asset) => current && setResult({ key, stock: asset.current_stock, error: null }),
      (err: Error) => current && setResult({ key, stock: null, error: err.message }),
    );
    return () => {
      current = false;
    };
  }, [assetId, key]);

  const own = result?.key === key ? result : null;
  return { stock: own?.stock ?? null, error: own?.error ?? null, refresh };
}

export function ExitForm({ initialAssetId = "" }: { initialAssetId?: string }) {
  const { data: assets, error: loadError, reload } = useAssets();
  const [form, setForm] = useState<ExitFields>({ ...EMPTY, asset_id: initialAssetId });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const telemetry = useFormTelemetry("outbound_order");

  const asset = assets?.find((item) => String(item.id) === form.asset_id);
  // Starts on the asset's own office. The user can still choose the other one.
  const values: ExitFields = { ...form, asset_id: asset ? form.asset_id : "", office: form.office || asset?.office || "" };
  const { stock, error: stockError, refresh } = useStock(values.asset_id);
  const warning = overStockWarning(values.quantity, stock);

  function set(change: Partial<ExitFields>) {
    setForm((current) => ({ ...current, ...change }));
    telemetry.changed(Object.values({ ...values, ...change }).filter(Boolean).length);
    setErrors((current) => Object.fromEntries(Object.entries(current).filter(([field]) => !(field in change))));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setSaved(null);
    setFormError(null);
    const found = checkExit(values);
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first || !asset) {
      telemetry.failed(Object.keys(found), "browser", asset?.id);
      document.getElementById(first)?.focus();
      return;
    }
    setBusy(true);
    try {
      const quantity = Number(values.quantity);
      await createExit({
        asset_id: Number(values.asset_id),
        quantity,
        exit_type: values.exit_type as ExitType,
        assigned_to: values.exit_type === "allocation" ? values.assigned_to.trim() : null,
        office: values.office as Office,
      }, asset, Boolean(warning));
      telemetry.saved();
      setSaved(`Exit registered: ${quantity} × ${asset.name} (${asset.sku}).`);
      setForm(EMPTY);
      refresh();
    } catch (err) {
      const apiError = err as ApiError;
      if (apiError.status === 400) {
        // Not enough stock: the API's message goes next to the quantity, with fresh stock.
        setErrors({ quantity: apiError.message });
        refresh();
      } else {
        telemetry.failed(Object.keys(apiError.fields ?? {}), "api", asset.id);
        setErrors(apiError.fields ?? {});
        setFormError(apiError.message);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="max-w-2xl space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {saved && <SuccessBox>{saved}</SuccessBox>}
      {loadError && <ErrorBox onRetry={reload}>Couldn&apos;t load the assets. {loadError}</ErrorBox>}
      {formError && <ErrorBox>{formError}</ErrorBox>}

      <Field id="asset_id" label="Asset" error={errors.asset_id}>
        <AssetSelect
          assets={assets}
          value={values.asset_id}
          error={errors.asset_id}
          onChange={(next) => set({ asset_id: next ? String(next.id) : "", office: next?.office ?? "" })}
        />
      </Field>

      {values.asset_id && (stockError ? (
        <ErrorBox onRetry={refresh}>Couldn&apos;t check the stock. {stockError}</ErrorBox>
      ) : (
        <p aria-live="polite" className="rounded-lg bg-slate-50 px-4 py-3 text-sm text-slate-600 ring-1 ring-inset ring-slate-200">
          Current stock:{" "}
          {stock === null ? "checking…" : <strong data-testid="stock" className="text-base tabular-nums text-slate-900">{stock}</strong>}
        </p>
      ))}

      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <Field id="quantity" label="Quantity" error={errors.quantity}>
            <input id="quantity" type="number" min={1} step={1} inputMode="numeric" value={values.quantity}
              onChange={(e) => set({ quantity: e.target.value })} aria-invalid={!!errors.quantity}
              aria-describedby={errors.quantity ? "quantity-error" : warning ? "quantity-warning" : undefined}
              className={inputClass(errors.quantity)} />
          </Field>
          {warning && !errors.quantity && (
            <p id="quantity-warning" role="alert" className="mt-1 rounded-md bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 ring-1 ring-inset ring-amber-600/20">
              {warning}
            </p>
          )}
        </div>
        <Field id="office" label="Office" error={errors.office}>
          <select id="office" value={values.office} onChange={(e) => set({ office: e.target.value as Office | "" })}
            aria-invalid={!!errors.office} aria-describedby={errors.office ? "office-error" : undefined} className={inputClass(errors.office)}>
            <option value="">Choose an office…</option>
            {OFFICES.map((office) => <option key={office} value={office}>{office}</option>)}
          </select>
        </Field>
      </div>

      <Field id="exit_type" label="Exit type" error={errors.exit_type}>
        <select id="exit_type" value={values.exit_type} onChange={(e) => set({ exit_type: e.target.value as ExitType | "", assigned_to: "" })}
          aria-invalid={!!errors.exit_type} aria-describedby={errors.exit_type ? "exit_type-error" : undefined} className={inputClass(errors.exit_type)}>
          <option value="">Choose a type…</option>
          {EXIT_TYPES.map((type) => <option key={type} value={type}>{EXIT_TYPE_LABELS[type]}</option>)}
        </select>
      </Field>

      {values.exit_type === "allocation" && (
        <Field id="assigned_to" label="Assigned to" error={errors.assigned_to}>
          <input id="assigned_to" value={values.assigned_to} maxLength={120} placeholder="Employee ID, e.g. EMP-0042"
            onChange={(e) => set({ assigned_to: e.target.value })} aria-invalid={!!errors.assigned_to}
            aria-describedby={errors.assigned_to ? "assigned_to-error" : undefined} className={inputClass(errors.assigned_to)} />
        </Field>
      )}

      <SubmitButton busy={busy}>Register exit</SubmitButton>
    </form>
  );
}
