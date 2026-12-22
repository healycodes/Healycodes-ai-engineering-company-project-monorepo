"use client";

import Link from "next/link";
import { useState, type ChangeEvent, type FormEvent } from "react";
import { ApiError, errorMessage, updateMyProfile } from "@/lib/api";
import { Field, FormAlert } from "./AuthForm";
import { useSession } from "./RequireAuth";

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

  const set = (key: keyof typeof values) => (e: ChangeEvent<HTMLInputElement>) => {
    setValues((v) => ({ ...v, [key]: e.target.value }));
    setStatus(null);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const profile = await updateMyProfile(values);
      setMe({ ...me, profile });
      setStatus({ kind: "ok", text: "Profile saved." });
    } catch (err) {
      if (err instanceof ApiError) setErrors(err.fields);
      setStatus({ kind: "error", text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 md:grid-cols-[1fr_18rem]">
      <form onSubmit={submit} className="card space-y-4 p-6">
        <h2 className="text-sm font-semibold text-slate-900">Profile</h2>
        <Field label="Full name" name="name" autoComplete="name" value={values.name} onChange={set("name")} error={errors.name} />
        <Field label="Phone" name="phone" type="tel" autoComplete="tel" value={values.phone} onChange={set("phone")} error={errors.phone} />
        <Field label="Address" name="address" autoComplete="street-address" value={values.address} onChange={set("address")} error={errors.address} />
        {status && <FormAlert kind={status.kind}>{status.text}</FormAlert>}
        <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
      </form>
      <aside className="card space-y-3 self-start p-6 text-sm">
        <h2 className="font-semibold text-slate-900">Account</h2>
        <div>
          <p className="text-xs uppercase tracking-wide text-slate-500">Email</p>
          <p className="break-all font-medium text-slate-900">{me.email}</p>
        </div>
        <div>
          <p className="text-xs uppercase tracking-wide text-slate-500">Role</p>
          <p className="font-medium text-slate-900">{ROLE_LABEL[me.role]}</p>
        </div>
        <p className="text-xs text-slate-500">Email and role belong to your account. Name and contact details are your profile.</p>
        <Link href="/account/change-password" className="inline-block text-sm font-medium text-nexova-accent hover:underline">
          Change password
        </Link>
      </aside>
    </div>
  );
}
