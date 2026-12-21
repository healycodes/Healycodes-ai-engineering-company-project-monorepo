import type { CandidateStatus, ProcessStage, VacancyStatus } from "@repo/shared-types/types";

type Tone = "green" | "blue" | "amber" | "slate" | "red" | "indigo";

const tones: Record<Tone, string> = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  blue: "bg-sky-50 text-sky-700 ring-sky-600/20",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/20",
  slate: "bg-slate-100 text-slate-600 ring-slate-500/20",
  red: "bg-rose-50 text-rose-700 ring-rose-600/20",
  indigo: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
};

const statusTone: Record<CandidateStatus | VacancyStatus | ProcessStage, Tone> = {
  Active: "green",
  "In process": "blue",
  Hired: "indigo",
  Inactive: "slate",
  Open: "green",
  "In progress": "blue",
  Closed: "slate",
  "On hold": "amber",
  Screening: "slate",
  Interview: "blue",
  "Technical test": "blue",
  "Final interview": "blue",
  Offer: "amber",
  Rejected: "red",
};

export function Badge({ children, tone }: { children: string; tone?: Tone }) {
  const resolved = tone ?? statusTone[children as keyof typeof statusTone] ?? "slate";
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tones[resolved]}`}>
      {children}
    </span>
  );
}
