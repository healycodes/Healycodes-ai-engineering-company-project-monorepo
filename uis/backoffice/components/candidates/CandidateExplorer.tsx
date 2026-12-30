"use client";

import { useEffect, useMemo, useState } from "react";
import {
  filterCandidatesByAvailability, filterCandidatesBySeniority, filterCandidatesBySkills, filterCandidatesByStatus,
  findCandidateByEmail, findCandidateById, sortByMultipleFields, sortCandidatesByExperience, sortCandidatesBySalary,
} from "@repo/shared-types/domain";
import type { AvailabilityStatus, Candidate, CandidateStatus, SeniorityLevel } from "@repo/shared-types/types";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Source } from "@/components/ui/Source";
import { formatSalary } from "@/lib/format";
import { track } from "@/lib/telemetry";

const statuses: CandidateStatus[] = ["Active", "In process", "Hired", "Inactive"];
const seniorities: SeniorityLevel[] = ["Junior", "Semi-Senior", "Senior", "Lead", "Executive"];
const availabilities: AvailabilityStatus[] = ["Immediate", "2 weeks", "1 month", "Not available"];

type SortKey = "none" | "experience-desc" | "experience-asc" | "salary-asc" | "salary-desc" | "status-experience";

const sortLabels: Record<SortKey, string> = {
  none: "No sorting",
  "experience-desc": "Experience, most first",
  "experience-asc": "Experience, least first",
  "salary-asc": "Expected salary, lowest first",
  "salary-desc": "Expected salary, highest first",
  "status-experience": "Status, then experience (multi-field)",
};

const control = "rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";

export function CandidateExplorer({ candidates }: { candidates: Candidate[] }) {
  const [lookup, setLookup] = useState("");
  const [status, setStatus] = useState<CandidateStatus | "">("");
  const [seniority, setSeniority] = useState<SeniorityLevel | "">("");
  const [availability, setAvailability] = useState<AvailabilityStatus[]>([]);
  const [skills, setSkills] = useState("");
  const [sort, setSort] = useState<SortKey>("none");

  const { rows, applied } = useMemo(() => {
    const used: string[] = [];
    let result = candidates;
    const query = lookup.trim();
    if (query) {
      // An "@" means email; anything else is treated as an ID. Both are linear searches.
      const found = query.includes("@") ? findCandidateByEmail(result, query) : findCandidateById(result, query);
      used.push(query.includes("@") ? "findCandidateByEmail" : "findCandidateById");
      result = found ? [found] : [];
    }
    if (status) { result = filterCandidatesByStatus(result, status); used.push("filterCandidatesByStatus"); }
    if (seniority) { result = filterCandidatesBySeniority(result, seniority); used.push("filterCandidatesBySeniority"); }
    if (availability.length > 0) { result = filterCandidatesByAvailability(result, availability); used.push("filterCandidatesByAvailability"); }
    const skillList = skills.split(",").map((skill) => skill.trim()).filter(Boolean);
    if (skillList.length > 0) { result = filterCandidatesBySkills(result, skillList); used.push("filterCandidatesBySkills"); }

    if (sort === "experience-asc" || sort === "experience-desc") {
      result = sortCandidatesByExperience(result, sort === "experience-asc" ? "asc" : "desc");
      used.push("sortCandidatesByExperience");
    } else if (sort === "salary-asc" || sort === "salary-desc") {
      result = sortCandidatesBySalary(result, sort === "salary-asc" ? "asc" : "desc");
      used.push("sortCandidatesBySalary");
    } else if (sort === "status-experience") {
      result = sortByMultipleFields(result, [
        { field: "status", ascending: true },
        { field: "yearsOfExperience", ascending: false },
      ]);
      used.push("sortByMultipleFields");
    }
    return { rows: result, applied: used };
  }, [candidates, lookup, status, seniority, availability, skills, sort]);

  const filtersUsed = [
    lookup.trim() && (lookup.includes("@") ? "email" : "id"),
    status && "status", seniority && "seniority", availability.length > 0 && "availability",
    skills.trim() && "skills", sort !== "none" && "sort",
  ].filter(Boolean).join(",");

  useEffect(() => {
    if (!filtersUsed) return;
    // Waits until the person stops changing filters. Sends which ones, never what was typed.
    const timer = setTimeout(() => {
      track("candidate_search_performed", { filters_used: filtersUsed.split(","), results_count: rows.length });
    }, 1_000);
    return () => clearTimeout(timer);
  }, [filtersUsed, rows]);

  const toggleAvailability = (value: AvailabilityStatus) =>
    setAvailability((current) => (current.includes(value) ? current.filter((item) => item !== value) : [...current, value]));

  const reset = () => {
    setLookup(""); setStatus(""); setSeniority(""); setAvailability([]); setSkills(""); setSort("none");
  };

  return (
    <Card className="mb-6">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Find by ID or email
          <input className={control} value={lookup} onChange={(e) => setLookup(e.target.value)} placeholder="C-2024-0451 or name@example.com" />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Status
          <select className={control} value={status} onChange={(e) => setStatus(e.target.value as CandidateStatus | "")}>
            <option value="">All statuses</option>
            {statuses.map((value) => <option key={value}>{value}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Seniority
          <select className={control} value={seniority} onChange={(e) => setSeniority(e.target.value as SeniorityLevel | "")}>
            <option value="">All levels</option>
            {seniorities.map((value) => <option key={value}>{value}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Must have all skills (comma separated)
          <input className={control} value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="TypeScript, Node.js" />
        </label>
        <fieldset className="md:col-span-2 text-xs font-medium text-slate-600">
          <legend className="mb-1">Availability</legend>
          <div className="flex flex-wrap gap-2">
            {availabilities.map((value) => (
              <label key={value} className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm font-normal ${availability.includes(value) ? "border-indigo-500 bg-indigo-50 text-indigo-700" : "border-slate-300 bg-white text-slate-700"}`}>
                <input type="checkbox" className="sr-only" checked={availability.includes(value)} onChange={() => toggleAvailability(value)} />
                {value}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Sort
          <select className={control} value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
            {(Object.keys(sortLabels) as SortKey[]).map((key) => <option key={key} value={key}>{sortLabels[key]}</option>)}
          </select>
        </label>
        <div className="flex items-end">
          <button type="button" onClick={reset} className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
            Reset
          </button>
        </div>
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
        <p className="text-sm text-slate-600" aria-live="polite">
          <span className="font-semibold text-slate-900">{rows.length}</span> of {candidates.length} candidates
        </p>
        {applied.length > 0 && <Source fn={applied} />}
      </div>

      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="py-2 pr-4 font-medium">Candidate</th>
              <th scope="col" className="py-2 pr-4 font-medium">Status</th>
              <th scope="col" className="py-2 pr-4 font-medium">Seniority</th>
              <th scope="col" className="py-2 pr-4 font-medium text-right">Years</th>
              <th scope="col" className="py-2 pr-4 font-medium text-right">Expected salary</th>
              <th scope="col" className="py-2 pr-4 font-medium">Availability</th>
              <th scope="col" className="py-2 font-medium">Skills</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((candidate) => (
              <tr key={candidate.id} className="align-top">
                <td className="py-3 pr-4">
                  <p className="font-medium text-slate-900">{candidate.fullName}</p>
                  <p className="text-xs text-slate-500">{candidate.id} · {candidate.location}</p>
                </td>
                <td className="py-3 pr-4"><Badge>{candidate.status}</Badge></td>
                <td className="py-3 pr-4 text-slate-700">{candidate.seniority}</td>
                <td className="py-3 pr-4 text-right tabular-nums">{candidate.yearsOfExperience}</td>
                <td className="py-3 pr-4 text-right tabular-nums">{formatSalary(candidate.expectedSalary)}</td>
                <td className="py-3 pr-4 text-slate-700">{candidate.availability}</td>
                <td className="py-3">
                  <div className="flex flex-wrap gap-1">
                    {candidate.skills.map((skill) => (
                      <span key={skill} className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700">{skill}</span>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr><td colSpan={7} className="py-8 text-center text-slate-500">No candidates match these filters.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
