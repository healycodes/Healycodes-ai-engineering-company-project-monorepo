"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ApiError, forgotPassword } from "@/lib/api";
import { Field, FormAlert } from "./AuthForm";

const CONFIRMATION = "If that address is registered, you'll receive a link shortly.";

export function ForgotPasswordForm() {
  const [email, setEmail] = useState("");
  const [fieldError, setFieldError] = useState<string>();
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      setFieldError("Enter a valid email address.");
      return;
    }
    setFieldError(undefined);
    setBusy(true);
    try {
      await forgotPassword(email);
      setSent(true); // same message whether or not the address exists
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) setFieldError("Enter a valid email address.");
      else setError((e as Error).message); // only real failures (e.g. the API is down)
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {sent && (
        <FormAlert kind="ok">
          {CONFIRMATION} The link works once and expires after a short time. Check your spam folder too.
        </FormAlert>
      )}
      {error && <FormAlert>{error}</FormAlert>}
      <fieldset disabled={sent || busy} className="space-y-4 disabled:opacity-70">
        <Field label="Email" name="email" type="email" autoComplete="email" value={email}
          onChange={(e) => setEmail(e.target.value)} error={fieldError} autoFocus />
        <button className="btn btn-primary w-full">{busy ? "Sending…" : sent ? "Link sent" : "Send reset link"}</button>
      </fieldset>
      <p className="text-center text-sm">
        <Link href="/login" className="font-medium text-nexova-accent hover:underline">Back to log in</Link>
      </p>
    </form>
  );
}
