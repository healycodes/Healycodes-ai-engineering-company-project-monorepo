"use client";

import Link from "next/link";
import { useState, type ChangeEvent, type FormEvent } from "react";
import { ApiError, changePassword } from "@/lib/api";
import { passwordProblem } from "@/lib/session";
import { Field, FormAlert } from "./AuthForm";

const EMPTY = { current: "", next: "", confirm: "" };

export function ChangePasswordForm() {
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<keyof typeof EMPTY, string>>>({});
  const [status, setStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const set = (key: keyof typeof EMPTY) => (e: ChangeEvent<HTMLInputElement>) => {
    setValues((v) => ({ ...v, [key]: e.target.value }));
    setErrors((err) => ({ ...err, [key]: undefined }));
    setStatus(null);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = {
      current: values.current ? undefined : "Enter your current password.",
      next: passwordProblem(values.next) ?? (values.next === values.current && values.next ? "Choose a different password." : undefined),
      confirm: values.confirm !== values.next ? "The new password and the confirmation don't match." : undefined,
    };
    setErrors(found);
    if (found.current || found.next || found.confirm) return; // nothing is sent until they match
    setBusy(true);
    try {
      await changePassword(values.current, values.next);
      setValues(EMPTY);
      setStatus({ kind: "ok", text: "Your password has been changed. Other devices have been logged out." });
    } catch (e) {
      if (e instanceof ApiError && e.status === 400 && /current password/i.test(e.message)) {
        setErrors({ current: e.message });
      } else if (e instanceof ApiError && e.status === 422) {
        setErrors({ next: e.fields.new_password ?? e.message });
      }
      setStatus({ kind: "error", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="card max-w-xl space-y-4 p-6">
        <Field label="Current password" name="current" type="password" autoComplete="current-password"
          value={values.current} onChange={set("current")} error={errors.current} />
        <Field label="New password" name="next" type="password" autoComplete="new-password"
          value={values.next} onChange={set("next")} error={errors.next} hint="At least 8 characters." />
        <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password"
          value={values.confirm} onChange={set("confirm")} error={errors.confirm} />
        {status && <FormAlert kind={status.kind}>{status.text}</FormAlert>}
        <div className="flex items-center gap-4">
          <button disabled={busy} className="btn btn-primary">
            {busy ? "Saving…" : "Change password"}
          </button>
          <Link href="/account/profile" className="text-sm text-slate-600 hover:underline">Back to my profile</Link>
        </div>
    </form>
  );
}
