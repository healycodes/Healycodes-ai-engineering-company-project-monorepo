"use client";

import { useState } from "react";
import { validateCandidate } from "@repo/shared-types/domain";
import type { Candidate } from "@repo/shared-types/types";
import { Card } from "@/components/ui/Card";

type Field = "fullName" | "email" | "phone" | "yearsOfExperience" | "currentSalary" | "expectedSalary" | "skills";

const fields: Array<{ key: Field; label: string; type: "text" | "number" | "email" }> = [
  { key: "fullName", label: "Full name", type: "text" },
  { key: "email", label: "Email", type: "email" },
  { key: "phone", label: "Phone", type: "text" },
  { key: "yearsOfExperience", label: "Years of experience", type: "number" },
  { key: "currentSalary", label: "Current salary (monthly)", type: "number" },
  { key: "expectedSalary", label: "Expected salary (monthly)", type: "number" },
  { key: "skills", label: "Skills (comma separated)", type: "text" },
];

const broken: Partial<Candidate> = {
  fullName: "", email: "not-an-email", phone: " ", yearsOfExperience: 51, currentSalary: 0, expectedSalary: -100, skills: [],
};

/** Edits a synthetic candidate and runs validateCandidate on every keystroke. */
export function CandidateValidator({ initial }: { initial: Candidate }) {
  const [candidate, setCandidate] = useState<Candidate>(initial);
  const result = validateCandidate(candidate);

  const valueOf = (key: Field) => (key === "skills" ? candidate.skills.join(", ") : String(candidate[key]));

  const update = (key: Field, raw: string) =>
    setCandidate((current) => ({
      ...current,
      [key]: key === "skills"
        ? (raw.trim() === "" ? [] : raw.split(",").map((skill) => skill.trim()))
        : fields.find((field) => field.key === key)!.type === "number" ? (raw === "" ? Number.NaN : Number(raw)) : raw,
    }));

  return (
    <Card title="Try the candidate rules" source="validateCandidate" className="lg:col-span-3">
      <form noValidate onSubmit={(event) => event.preventDefault()} className="grid gap-4 sm:grid-cols-2">
        {fields.map((field) => (
          <label key={field.key} className={`flex flex-col gap-1 text-xs font-medium text-slate-600 ${field.key === "skills" ? "sm:col-span-2" : ""}`}>
            {field.label}
            <input
              type={field.type}
              value={Number.isNaN(candidate[field.key]) ? "" : valueOf(field.key)}
              onChange={(event) => update(field.key, event.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
          </label>
        ))}
      </form>

      <div className="mt-5 flex flex-wrap gap-2">
        <button type="button" onClick={() => setCandidate({ ...initial, ...broken })} className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
          Load an invalid example
        </button>
        <button type="button" onClick={() => setCandidate(initial)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
          Reset
        </button>
      </div>

      <div
        aria-live="polite"
        className={`mt-5 rounded-lg px-4 py-3 text-sm ${result.valid ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"}`}
      >
        {result.valid ? (
          <p className="font-medium">Valid candidate: all 7 rules pass.</p>
        ) : (
          <>
            <p className="font-medium">{result.errors.length} {result.errors.length === 1 ? "rule fails" : "rules fail"}:</p>
            <ul className="mt-1 list-disc pl-5">
              {result.errors.map((error) => <li key={error}>{error}</li>)}
            </ul>
          </>
        )}
      </div>
    </Card>
  );
}
