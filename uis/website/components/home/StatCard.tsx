import type { Accent } from "@/content/site";
import { accentText } from "@/components/ui/accent";

export function StatCard({ value, label, accent }: { value: string; label: string; accent: Accent }) {
  return (
    <div className="p-6 bg-slate-900/60 border border-slate-800/80 rounded-3xl text-center">
      <span className={`text-4xl font-heading font-extrabold ${accentText[accent]}`}>{value}</span>
      <p className="text-xs text-slate-400 mt-2 font-light">{label}</p>
    </div>
  );
}
