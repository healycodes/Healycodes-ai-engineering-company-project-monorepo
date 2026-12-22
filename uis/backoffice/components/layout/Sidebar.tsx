"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const nav = [
  { href: "/", label: "Dashboard", hint: "Pipeline KPIs" },
  { href: "/candidates", label: "Candidates", hint: "Filter, sort, search" },
  { href: "/matching", label: "Vacancy matching", hint: "Ranked shortlists" },
  { href: "/checks", label: "Data checks", hint: "Validation rules" },
  { href: "/incidents", label: "Incident analysis", hint: "Support ticket CSV" },
  { href: "/suppliers", label: "Suppliers", hint: "Directory and rates" },
];

export function Sidebar() {
  const pathname = usePathname();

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
      <div className="mt-auto hidden lg:block p-6 text-xs text-slate-500 border-t border-slate-800">
        Synthetic sample data. Scores are advisory: a consultant makes every decision.
      </div>
    </aside>
  );
}
