import Link from "next/link";
import type { InputHTMLAttributes, ReactNode } from "react";

export function AuthCard({ title, subtitle, children, footer }: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="flex flex-1 items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md">
        <Link href="/" className="mb-6 flex items-center justify-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-nexova text-lg font-bold text-white">N</span>
          <span className="text-sm font-semibold text-slate-900">Nexova Talent Pipeline</span>
        </Link>
        <section className="card p-7">
          <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
          <p className="mt-1 text-sm text-slate-600">{subtitle}</p>
          <div className="mt-6">{children}</div>
        </section>
        <p className="mt-5 text-center text-sm text-slate-600">{footer}</p>
      </div>
    </div>
  );
}

export function Field({
  label,
  name,
  error,
  hint,
  ...input
}: InputHTMLAttributes<HTMLInputElement> & { label: string; name: string; error?: string; hint?: string }) {
  const describedBy = error ? `${name}-error` : hint ? `${name}-hint` : undefined;
  return (
    <label className="block space-y-1">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <input
        id={name}
        name={name}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy}
        className={`field ${error ? "border-rose-400 focus:border-rose-500 focus:ring-rose-200" : ""}`}
        {...input}
      />
      {error ? (
        <span id={`${name}-error`} className="block text-xs text-rose-600">{error}</span>
      ) : hint ? (
        <span id={`${name}-hint`} className="block text-xs text-slate-500">{hint}</span>
      ) : null}
    </label>
  );
}

export function FormAlert({ kind = "error", children }: { kind?: "error" | "info" | "ok"; children: ReactNode }) {
  const styles = {
    error: "border-rose-200 bg-rose-50 text-rose-700",
    info: "border-amber-200 bg-amber-50 text-amber-800",
    ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
  }[kind];
  return (
    <p role={kind === "error" ? "alert" : "status"} className={`rounded-lg border px-3 py-2 text-sm ${styles}`}>
      {children}
    </p>
  );
}
