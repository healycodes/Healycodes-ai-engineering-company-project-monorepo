"use client";

import { useState, type FormEvent } from "react";
import { useFormTelemetry } from "@/components/telemetry/useFormTelemetry";
import { ApiError, register, safeNext } from "@/lib/auth";
import { Field, FormAlert, submitClass } from "./AuthCard";

const EMPTY = { email: "", password: "", confirm: "", name: "", phone: "", address: "" };
type Values = typeof EMPTY;

function validate(v: Values): Partial<Record<keyof Values, string>> {
  const errors: Partial<Record<keyof Values, string>> = {};
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email.trim())) errors.email = "Enter a valid email address.";
  if (v.password.length < 8) errors.password = "Use at least 8 characters.";
  else if (v.password.length > 72) errors.password = "Use 72 characters or fewer.";
  if (v.confirm !== v.password) errors.confirm = "The passwords don't match.";
  return errors;
}

export function RegisterForm() {
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<keyof Values, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const telemetry = useFormTelemetry("register");

  const set = (key: keyof Values) => (e: React.ChangeEvent<HTMLInputElement>) => {
    const next = { ...values, [key]: e.target.value };
    setValues(next);
    telemetry.changed(Object.values(next).filter(Boolean).length);
    if (errors[key]) setErrors((err) => ({ ...err, [key]: undefined }));
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    const found = validate(values);
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first) {
      telemetry.failed(Object.keys(found), "browser");
      event.currentTarget.querySelector<HTMLInputElement>(`#${first}`)?.focus();
      return;
    }
    setBusy(true);
    try {
      await register(values);
      telemetry.saved();
      window.location.replace(safeNext(new URLSearchParams(window.location.search).get("next")));
    } catch (e) {
      if (e instanceof ApiError && Object.keys(e.fields).length) {
        telemetry.failed(Object.keys(e.fields), "api");
        setErrors(e.fields as Partial<Record<keyof Values, string>>);
        setFormError(e.status === 409 ? null : e.message);
      } else {
        setFormError((e as Error).message);
      }
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {formError && <FormAlert>{formError}</FormAlert>}
      <Field label="Email" name="email" type="email" autoComplete="email" value={values.email}
        onChange={set("email")} error={errors.email} autoFocus />
      <Field label="Password" name="password" type="password" autoComplete="new-password" value={values.password}
        onChange={set("password")} error={errors.password} hint="At least 8 characters." />
      <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password" value={values.confirm}
        onChange={set("confirm")} error={errors.confirm} />
      <fieldset className="space-y-4 border-t border-slate-100 pt-4">
        <legend className="text-xs font-semibold uppercase tracking-wide text-slate-500">Profile (optional)</legend>
        <Field label="Full name" name="name" autoComplete="name" value={values.name} onChange={set("name")} error={errors.name} />
        <Field label="Phone" name="phone" type="tel" autoComplete="tel" value={values.phone} onChange={set("phone")} error={errors.phone} />
        <Field label="Address" name="address" autoComplete="street-address" value={values.address} onChange={set("address")} error={errors.address} />
      </fieldset>
      <button className={submitClass} disabled={busy}>
        {busy ? "Creating your account…" : "Create account"}
      </button>
    </form>
  );
}
