import Link from "next/link";
import { Icon } from "@/components/ui/Icon";

export function Logo() {
  return (
    <Link href="/" className="group flex items-center gap-2.5" aria-label="Nexova Solutions homepage">
      <div className="text-right">
        <span className="block text-base font-heading font-extrabold tracking-tight text-white group-hover:text-blue-400 transition-colors">
          Nexova<span className="text-blue-500">.</span>
        </span>
        <span className="block text-[9px] uppercase font-bold tracking-[0.2em] text-slate-400 -mt-1 group-hover:text-slate-300 transition-colors">
          Solutions
        </span>
      </div>
      <div className="relative flex items-center justify-center">
        <div className="absolute -inset-1 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-500 to-sky-400 opacity-70 blur-xs group-hover:opacity-100 transition duration-500" />
        <div className="relative h-9 w-9 rounded-xl bg-slate-950 ring-1 ring-white/20 flex items-center justify-center shadow-xl overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-br from-blue-600/30 via-indigo-600/20 to-transparent" />
          <Icon name="layers" className="relative z-10 h-4 w-4 text-sky-300 group-hover:scale-110 transition-transform duration-300" />
        </div>
      </div>
    </Link>
  );
}
