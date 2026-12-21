import { Source } from "./Source";

export function StatTile({ label, value, detail, source }: { label: string; value: string; detail?: string; source: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-semibold tabular-nums text-slate-900">{value}</p>
      {detail && <p className="mt-1 text-xs text-slate-500">{detail}</p>}
      <div className="mt-3">
        <Source fn={source} />
      </div>
    </div>
  );
}
