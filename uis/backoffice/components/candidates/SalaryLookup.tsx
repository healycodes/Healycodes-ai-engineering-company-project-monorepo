"use client";

import { useMemo, useState } from "react";
import { binarySearchCandidateBySalary, sortCandidatesBySalary } from "@repo/shared-types/domain";
import type { Candidate } from "@repo/shared-types/types";
import { Card } from "@/components/ui/Card";
import { formatSalary } from "@/lib/format";

/** Shows the binary search step by step: it only works on a list sorted by expected salary. */
export function SalaryLookup({ candidates }: { candidates: Candidate[] }) {
  const sorted = useMemo(() => sortCandidatesBySalary(candidates, "asc"), [candidates]);
  const [target, setTarget] = useState(String(sorted[Math.floor(sorted.length / 2)]?.expectedSalary ?? ""));
  const value = Number(target);
  const index = target.trim() && Number.isFinite(value) ? binarySearchCandidateBySalary(sorted, value) : -1;
  const match = index >= 0 ? sorted[index] : undefined;

  return (
    <Card title="Exact expected-salary lookup" source={["sortCandidatesBySalary", "binarySearchCandidateBySalary"]}>
      <div className="flex flex-col gap-4 md:flex-row md:items-end">
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Expected salary
          <input
            type="number"
            min={0}
            value={target}
            onChange={(event) => setTarget(event.target.value)}
            className="w-40 rounded-lg border border-slate-300 px-3 py-2 text-sm tabular-nums focus:border-indigo-500 focus:outline-none"
          />
        </label>
        <p className="text-sm text-slate-700" aria-live="polite">
          {match
            ? <>Found at index <strong>{index}</strong> of the sorted list: <strong>{match.fullName}</strong> ({match.id}).</>
            : <>No candidate expects exactly {target ? formatSalary(value) : "that amount"} (result −1).</>}
        </p>
      </div>
      <ol className="mt-4 flex flex-wrap gap-2 text-xs">
        {sorted.map((candidate, position) => (
          <li
            key={candidate.id}
            className={`rounded-md border px-2 py-1 tabular-nums ${position === index ? "border-indigo-500 bg-indigo-50 text-indigo-700" : "border-slate-200 text-slate-600"}`}
          >
            [{position}] {formatSalary(candidate.expectedSalary)}
          </li>
        ))}
      </ol>
    </Card>
  );
}
