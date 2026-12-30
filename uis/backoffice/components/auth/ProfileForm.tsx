"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Card } from "@/components/ui/Card";
import { useFormTelemetry } from "@/components/telemetry/useFormTelemetry";
import { ApiError, updateMyProfile } from "@/lib/auth";
import { Field, FormAlert } from "./AuthCard";
import { useSession } from "./SessionProvider";

const ROLE_LABEL = { admin: "Admin", manager: "Manager", user: "User" } as const;

export function ProfileForm() {
  const { me, setMe } = useSession();
  const [values, setValues] = useState({
    name: me.profile?.name ?? "",
    phone: me.profile?.phone ?? "",
    address: me.profile?.address ?? "",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const telemetry = useFormTelemetry("profile");

  const set = (key: keyof typeof values) => (e: React.ChangeEvent<HTMLInputElement>) => {
    const next = { ...values, [key]: e.target.value };
    setValues(next);
    telemetry.changed(Object.values(next).filter(Boolean).length);
    setStatus(null);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const profile = await updateMyProfile(values);
      telemetry.saved();
      setMe({ ...me, profile });
      setStatus({ kind: "ok", text: "Profile saved." });
    } catch (e) {
      if (e instanceof ApiError) {
        telemetry.failed(Object.keys(e.fields), "api");
        setErrors(e.fields);
      }
      setStatus({ kind: "error", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
      <Card title="Profile">
        <form onSubmit={submit} className="space-y-4">
          <Field label="Full name" name="name" autoComplete="name" value={values.name} onChange={set("name")} error={errors.name} />
          <Field label="Phone" name="phone" type="tel" autoComplete="tel" value={values.phone} onChange={set("phone")} error={errors.phone} />
          <Field label="Address" name="address" autoComplete="street-address" value={values.address} onChange={set("address")} error={errors.address} />
          {status && <FormAlert kind={status.kind}>{status.text}</FormAlert>}
          <button
            disabled={busy}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-60"
          >
            {busy ? "Saving…" : "Save changes"}
          </button>
        </form>
      </Card>
      <Card title="Account" className="self-start">
        <dl className="space-y-3 text-sm">
          <div>
            <dt className="text-xs uppercase tracking-wide text-slate-500">Email</dt>
            <dd className="font-medium text-slate-900 break-all">{me.email}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase tracking-wide text-slate-500">Role</dt>
            <dd className="font-medium text-slate-900">{ROLE_LABEL[me.role]}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase tracking-wide text-slate-500">Member since</dt>
            <dd className="text-slate-700">{new Date(me.created_at).toLocaleDateString("en-GB", { dateStyle: "medium" })}</dd>
          </div>
        </dl>
        <p className="mt-4 text-xs text-slate-500">Email and role belong to your account. Name and contact details are your profile.</p>
        <Link href="/account/change-password" className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline">
          Change password
        </Link>
      </Card>
    </div>
  );
}
