"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSession } from "@/components/auth/SessionProvider";
import { logout } from "@/lib/auth";

const nav = [
  { href: "/", label: "Dashboard", hint: "Pipeline KPIs" },
  { href: "/knowledge", label: "Sales assistant", hint: "Prices, times, objections" },
  { href: "/candidates", label: "Candidates", hint: "Filter, sort, search" },
  { href: "/matching", label: "Vacancy matching", hint: "Ranked shortlists" },
  { href: "/checks", label: "Data checks", hint: "Validation rules" },
  { href: "/incident-manager", label: "Incident manager", hint: "Register and follow up" },
  { href: "/incidents", label: "Incident analysis", hint: "Support ticket CSV" },
  { href: "/suppliers", label: "Suppliers", hint: "Directory and rates" },
  { href: "/inventory", label: "Inventory", hint: "Assets, entries and exits" },
  { href: "/reporting", label: "Weekly performance", hint: "Cost, deliveries, shortages" },
  { href: "/telemetry", label: "System health", hint: "Events, errors, latency" },
];

export function Sidebar() {
  const pathname = usePathname();
  const { me } = useSession();
  const displayName = me.profile?.name || me.email;

  return (
    <aside className="bg-slate-900 text-slate-300 lg:fixed lg:inset-y-0 lg:left-0 lg:w-64 flex flex-col">
      <div className="px-6 py-5 border-b border-slate-800">
        <p className="text-white font-bold tracking-tight">
          Nexova<span className="text-indigo-400">.</span> <span className="font-normal text-slate-400">Backoffice</span>
        </p>
        <p className="text-[11px] uppercase tracking-widest text-slate-500 mt-1">Talent Selection</p>
      </div>
      <nav aria-label="Backoffice" className="flex lg:flex-col gap-1 p-3 overflow-x-auto">
        {nav.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`shrink-0 rounded-lg px-3 py-2 transition-colors ${
                active ? "bg-indigo-600 text-white" : "hover:bg-slate-800 hover:text-white"
              }`}
            >
              <span className="block text-sm font-medium">{item.label}</span>
              <span className={`hidden lg:block text-xs ${active ? "text-indigo-100" : "text-slate-500"}`}>{item.hint}</span>
            </Link>
          );
        })}
      </nav>
      <div className="mt-auto border-t border-slate-800 p-4">
        <Link
          href="/account/profile"
          aria-current={pathname.startsWith("/account") ? "page" : undefined}
          className={`block rounded-lg px-3 py-2 transition-colors ${
            pathname.startsWith("/account") ? "bg-indigo-600 text-white" : "hover:bg-slate-800 hover:text-white"
          }`}
        >
          <span className="block truncate text-sm font-medium" title={me.email}>{displayName}</span>
          <span className="block text-xs text-slate-400"><span className="capitalize">{me.role}</span> · My profile</span>
        </Link>
        <button
          type="button"
          onClick={logout}
          className="mt-2 w-full rounded-lg border border-slate-700 px-3 py-2 text-left text-sm text-slate-300 hover:bg-slate-800 hover:text-white"
        >
          Log out
        </button>
        <p className="mt-4 hidden px-3 text-xs text-slate-500 lg:block">
          Synthetic sample data. Scores are advisory: a consultant makes every decision.
        </p>
      </div>
    </aside>
  );
}
