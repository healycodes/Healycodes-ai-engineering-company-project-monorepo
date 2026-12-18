"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";
import {
  explainCandidateScore, filterCandidatesBySkills, filterCandidatesByStatus, rankCandidatesForVacancy, validateVacancy,
} from "@repo/shared-types/domain";
import type { Candidate, Vacancy } from "@repo/shared-types/types";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Source } from "@/components/ui/Source";
import { formatSalary } from "@/lib/format";
import { ScoreBreakdown } from "./ScoreBreakdown";

export function VacancyMatcher({ candidates, vacancies }: { candidates: Candidate[]; vacancies: Vacancy[] }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const vacancy = vacancies.find((item) => item.id === params.get("vacancy")) ?? vacancies[0]!;

  const [availableOnly, setAvailableOnly] = useState(true);
  const [requiredOnly, setRequiredOnly] = useState(false);
  const [open, setOpen] = useState<string | null>(null);

  const ranked = useMemo(() => {
    // Hired and inactive candidates are left out unless the consultant asks for them.
    let pool = availableOnly
      ? [...filterCandidatesByStatus(candidates, "Active"), ...filterCandidatesByStatus(candidates, "In process")]
      : candidates;
    if (requiredOnly) pool = filterCandidatesBySkills(pool, vacancy.requiredSkills);
    return rankCandidatesForVacancy(pool, vacancy);
  }, [candidates, vacancy, availableOnly, requiredOnly]);

  const check = validateVacancy(vacancy);

  return (
    <div className="grid gap-6 xl:grid-cols-3">
      <Card title="Vacancy" source="validateVacancy" className="xl:col-span-1 self-start">
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600 mb-4">
          Choose a vacancy
          <select
            value={vacancy.id}
            onChange={(event) => { setOpen(null); router.replace(`${pathname}?vacancy=${event.target.value}`, { scroll: false }); }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          >
            {vacancies.map((item) => <option key={item.id} value={item.id}>{item.title} · {item.companyName}</option>)}
          </select>
        </label>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
          <dt className="text-slate-500">Status</dt><dd><Badge>{vacancy.status}</Badge></dd>
          <dt className="text-slate-500">Required</dt><dd className="text-slate-900">{vacancy.requiredSkills.join(", ")}</dd>
          <dt className="text-slate-500">Preferred</dt><dd className="text-slate-900">{vacancy.preferredSkills.join(", ") || "—"}</dd>
          <dt className="text-slate-500">Experience</dt><dd className="text-slate-900">{vacancy.minYearsExperience}–{vacancy.maxYearsExperience} years</dd>
          <dt className="text-slate-500">Seniority</dt><dd className="text-slate-900">{vacancy.requiredSeniority}</dd>
          <dt className="text-slate-500">English</dt><dd className="text-slate-900">{vacancy.requiredEnglishLevel} or higher</dd>
          <dt className="text-slate-500">Salary</dt><dd className="text-slate-900 tabular-nums">{formatSalary(vacancy.salaryRangeMin)}–{formatSalary(vacancy.salaryRangeMax)}</dd>
          <dt className="text-slate-500">Location</dt><dd className="text-slate-900">{vacancy.location}{vacancy.isRemote && vacancy.location !== "Remote" ? " (remote allowed)" : ""}</dd>
        </dl>
        <p className={`mt-4 rounded-lg px-3 py-2 text-xs ${check.valid ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
          {check.valid ? "Vacancy data passes all validation rules." : check.errors.join(" ")}
        </p>
      </Card>

      <Card className="xl:col-span-2">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-4 text-sm text-slate-700">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={availableOnly} onChange={(e) => setAvailableOnly(e.target.checked)} className="accent-indigo-600" />
              Active and in-process only
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={requiredOnly} onChange={(e) => setRequiredOnly(e.target.checked)} className="accent-indigo-600" />
              Has every required skill
            </label>
          </div>
          <Source fn={["rankCandidatesForVacancy", "explainCandidateScore"]} />
        </div>

        <p className="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
          Advisory ranking. Nobody is discarded automatically; the consultant decides who goes on the shortlist.
        </p>

        <ol className="divide-y divide-slate-100">
          {ranked.map(({ candidate, score }, position) => {
            const expanded = open === candidate.id;
            return (
              <li key={candidate.id} className="py-3">
                <button
                  type="button"
                  onClick={() => setOpen(expanded ? null : candidate.id)}
                  aria-expanded={expanded}
                  className="flex w-full items-center gap-4 text-left"
                >
                  <span className="w-6 text-sm tabular-nums text-slate-400">{position + 1}</span>
                  <span className="flex-1">
                    <span className="block font-medium text-slate-900">{candidate.fullName}</span>
                    <span className="block text-xs text-slate-500">{candidate.seniority} · {candidate.yearsOfExperience} yrs · {candidate.englishLevel} · <Badge>{candidate.status}</Badge></span>
                  </span>
                  <span className="hidden sm:block w-32 h-2 rounded-full bg-slate-100" aria-hidden="true">
                    <span className="block h-2 rounded-full bg-indigo-500" style={{ width: `${score}%` }} />
                  </span>
                  <span className="w-16 text-right text-lg font-semibold tabular-nums text-slate-900">{score}</span>
                  <span className="text-xs text-indigo-600">{expanded ? "Hide" : "Why?"}</span>
                </button>
                {expanded && (
                  <div className="mt-3 ml-10 rounded-lg bg-slate-50 p-3">
                    <ScoreBreakdown breakdown={explainCandidateScore(candidate, vacancy)} />
                  </div>
                )}
              </li>
            );
          })}
          {ranked.length === 0 && <li className="py-8 text-center text-sm text-slate-500">No candidates in this pool.</li>}
        </ol>
      </Card>
    </div>
  );
}
