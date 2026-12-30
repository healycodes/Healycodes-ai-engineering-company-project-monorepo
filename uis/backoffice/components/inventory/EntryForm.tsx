"use client";

import { useState, type FormEvent } from "react";
import type { ApiError } from "@/lib/auth";
import { OFFICES, checkEntry, createEntry, type EntryFields, type FieldErrors, type Office } from "@/lib/inventory";
import { AssetSelect, ErrorBox, Field, SubmitButton, SuccessBox, inputClass, useAssets } from "./shared";

const EMPTY: EntryFields = { asset_id: "", quantity: "", supplier: "", office: "" };

export function EntryForm({ initialAssetId = "" }: { initialAssetId?: string }) {
  const { data: assets, error: loadError, reload } = useAssets();
  const [form, setForm] = useState<EntryFields>({ ...EMPTY, asset_id: initialAssetId });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const asset = assets?.find((item) => String(item.id) === form.asset_id);
  // Starts on the asset's own office. The user can still choose the other one.
  const values: EntryFields = { ...form, asset_id: asset ? form.asset_id : "", office: form.office || asset?.office || "" };

  function set(change: Partial<EntryFields>) {
    setForm((current) => ({ ...current, ...change }));
    setErrors((current) => Object.fromEntries(Object.entries(current).filter(([field]) => !(field in change))));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setSaved(null);
    setFormError(null);
    const found = checkEntry(values);
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first) {
      document.getElementById(first)?.focus();
      return;
    }
    setBusy(true);
    try {
      const quantity = Number(values.quantity);
      await createEntry({
        asset_id: Number(values.asset_id),
        quantity,
        supplier: values.supplier.trim(),
        office: values.office as Office,
      });
      setSaved(`Entry registered: ${quantity} × ${asset?.name} (${asset?.sku}).`);
      setForm(EMPTY);
      void reload();
    } catch (err) {
      const apiError = err as ApiError;
      setErrors(apiError.fields ?? {});
      setFormError(apiError.message);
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

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="quantity" label="Quantity received" error={errors.quantity}>
          <input id="quantity" type="number" min={1} step={1} inputMode="numeric" value={values.quantity}
            onChange={(e) => set({ quantity: e.target.value })} aria-invalid={!!errors.quantity}
            aria-describedby={errors.quantity ? "quantity-error" : undefined} className={inputClass(errors.quantity)} />
        </Field>
        <Field id="office" label="Receiving office" error={errors.office}>
          <select id="office" value={values.office} onChange={(e) => set({ office: e.target.value as Office | "" })}
            aria-invalid={!!errors.office} aria-describedby={errors.office ? "office-error" : undefined} className={inputClass(errors.office)}>
            <option value="">Choose an office…</option>
            {OFFICES.map((office) => <option key={office} value={office}>{office}</option>)}
          </select>
        </Field>
      </div>

      <Field id="supplier" label="Supplier" error={errors.supplier}>
        <input id="supplier" value={values.supplier} maxLength={120} placeholder="e.g. TechDistrib Valencia S.L."
          onChange={(e) => set({ supplier: e.target.value })} aria-invalid={!!errors.supplier}
          aria-describedby={errors.supplier ? "supplier-error" : undefined} className={inputClass(errors.supplier)} />
      </Field>

      <SubmitButton busy={busy}>Register entry</SubmitButton>
    </form>
  );
}
