"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { ApiError, resetPassword } from "@/lib/api";
import { passwordProblem } from "@/lib/session";
import { Field, FormAlert } from "./AuthForm";

export function ResetPasswordForm() {
  const [token, setToken] = useState<string | null | undefined>(undefined); // undefined = not read yet
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<{ password?: string; confirm?: string }>({});
  const [linkError, setLinkError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    // The token comes from the emailed link: /reset-password?token=...
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setToken(new URLSearchParams(window.location.search).get("token"));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = { password: passwordProblem(password), confirm: confirm !== password ? "The passwords don't match." : undefined };
    setErrors(found);
    if (found.password || found.confirm || !token) return;
    setBusy(true);
    try {
      await resetPassword(token, password);
      window.location.replace("/login?reset=done");
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) setErrors({ password: e.fields.new_password ?? e.message });
      else setLinkError((e as Error).message);
      setBusy(false);
    }
  }

  if (token === undefined) return <p className="text-sm text-slate-500">Loading…</p>;

  if (!token || linkError) {
    return (
      <div className="space-y-4">
        <FormAlert>{linkError ?? "This page needs the link from your reset email. Request a new one."}</FormAlert>
        <Link href="/forgot-password" className="btn btn-primary w-full">Request a new reset link</Link>
      </div>
    );
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <Field label="New password" name="password" type="password" autoComplete="new-password" value={password}
        onChange={(e) => setPassword(e.target.value)} error={errors.password} hint="At least 8 characters." autoFocus />
      <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password" value={confirm}
        onChange={(e) => setConfirm(e.target.value)} error={errors.confirm} />
      <button className="btn btn-primary w-full" disabled={busy}>{busy ? "Saving…" : "Set new password"}</button>
    </form>
  );
}
