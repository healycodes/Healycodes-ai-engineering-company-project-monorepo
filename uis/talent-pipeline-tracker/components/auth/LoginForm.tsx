"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { ApiError, login } from "@/lib/api";
import { nextFromUrl } from "@/lib/session";
import { Field, FormAlert } from "./AuthForm";

export function LoginForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    // Read once from the URL after mount (no useSearchParams, so the page can be prerendered).
    const params = new URLSearchParams(window.location.search);
    if (params.get("reset") === "done") {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setNotice("Your password has been reset. Log in with your new password.");
    } else if (params.get("reason") === "expired") {
      setNotice("Your session has ended. Please log in again.");
    }
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setBusy(true);
    try {
      await login(email.trim(), password);
      window.location.replace(nextFromUrl());
    } catch (e) {
      setError(e instanceof ApiError && e.status === 422 ? "Enter a valid email address." : (e as Error).message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {notice && !error && <FormAlert kind={notice.startsWith("Your password has been reset") ? "ok" : "info"}>{notice}</FormAlert>}
      {error && <FormAlert>{error}</FormAlert>}
      <Field label="Email" name="email" type="email" autoComplete="email" value={email}
        onChange={(e) => setEmail(e.target.value)} autoFocus />
      <Field label="Password" name="password" type="password" autoComplete="current-password" value={password}
        onChange={(e) => setPassword(e.target.value)} />
      <p className="-mt-2 text-right text-sm">
        <Link href="/forgot-password" className="font-medium text-nexova-accent hover:underline">Forgot your password?</Link>
      </p>
      <button className="btn btn-primary w-full" disabled={busy}>
        {busy ? "Logging in…" : "Log in"}
      </button>
      <p className="text-center text-xs text-slate-500">
        New here? <Link href="/register" className="font-medium text-nexova-accent hover:underline">Create an account</Link>
      </p>
    </form>
  );
}
