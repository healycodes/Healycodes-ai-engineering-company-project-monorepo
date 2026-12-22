"use client";

import Link from "next/link";
import { useSession } from "@/components/auth/RequireAuth";
import { logout } from "@/lib/session";

export function UserMenu() {
  const { me } = useSession();
  return (
    <div className="flex items-center gap-2">
      <Link
        href="/account/profile"
        className="hidden max-w-48 truncate rounded-lg px-3 py-2 text-sm text-white/90 hover:bg-white/10 sm:block"
        title={me.email}
      >
        {me.profile?.name || me.email}
      </Link>
      <Link href="/account/profile" className="rounded-lg px-3 py-2 text-sm text-white/90 hover:bg-white/10 sm:hidden">
        Profile
      </Link>
      <button type="button" onClick={logout} className="rounded-lg border border-white/25 px-3 py-2 text-sm text-white hover:bg-white/10">
        Log out
      </button>
    </div>
  );
}
