// Milestone 2 tests from PR #1 (tests/utilities.spec.ts), ported to node:test so they run with no dependencies.
import assert from "node:assert/strict";
import { test } from "node:test";
import { sampleCandidates, sampleVacancy } from "../sample-data.ts";
import type { Candidate, SelectionProcess } from "../types/models.ts";
import {
  filterCandidatesByAvailability, filterCandidatesBySeniority, filterCandidatesBySkills,
  sortCandidatesByExperience, sortCandidatesBySalary,
} from "../domain/collections.ts";
import { binarySearchCandidateBySalary, findCandidateByEmail, findCandidateById } from "../domain/search.ts";
import {
  calculateAverageSalary, calculateCandidateScore, calculateVacancyFillRate, countCandidatesByStatus,
  explainCandidateScore, findTopSkills, groupCandidatesBySeniority, rankCandidatesForVacancy,
} from "../domain/transformations.ts";
import { isValidEmail, validateCandidate, validateVacancy } from "../domain/validations.ts";

// The original three Milestone 2 fixtures.
const m2 = sampleCandidates.slice(0, 3);
const [maria, juan, carolina] = m2 as [Candidate, Candidate, Candidate];

test("filters and sorts by Nexova fields without mutation", () => {
  assert.deepEqual(filterCandidatesBySkills(m2, ["typescript", "NODE.JS"]), [maria, carolina]);
  assert.equal(filterCandidatesBySkills(m2, []).length, 3);
  assert.deepEqual(filterCandidatesBySeniority(m2, "Senior"), [carolina]);
  assert.deepEqual(filterCandidatesByAvailability(m2, ["Immediate", "2 weeks"]), [juan, carolina]);
  assert.deepEqual(sortCandidatesBySalary(m2, "desc"), [carolina, maria, juan]);
  assert.deepEqual(sortCandidatesByExperience(m2, "asc"), [juan, maria, carolina]);
  assert.deepEqual(m2, [maria, juan, carolina]);
});

test("linear identity and email lookups and binary salary search", () => {
  assert.equal(findCandidateById(m2, maria.id), maria);
  assert.equal(findCandidateById(m2, "missing"), null);
  assert.equal(findCandidateByEmail(m2, "JUAN.PEREZ@EXAMPLE.COM"), juan);
  assert.equal(findCandidateByEmail([], "missing"), null);
  const sorted = sortCandidatesBySalary(m2, "asc");
  assert.equal(binarySearchCandidateBySalary(sorted, 4200), 1);
  assert.equal(binarySearchCandidateBySalary(sorted, 9999), -1);
  assert.equal(binarySearchCandidateBySalary([], 4200), -1);
});

test("candidate scoring respects all point ceilings and boundaries", () => {
  assert.equal(calculateCandidateScore(maria, sampleVacancy), 82);
  assert.equal(calculateCandidateScore(juan, sampleVacancy), 10);
  assert.equal(calculateCandidateScore(carolina, sampleVacancy), 100);
  assert.equal(calculateCandidateScore({ ...carolina, skills: [...carolina.skills, "React"] }, sampleVacancy), 100);
  assert.equal(calculateCandidateScore({ ...carolina, expectedSalary: 8400 }, sampleVacancy), 95);
  assert.equal(calculateCandidateScore({ ...carolina, expectedSalary: 8401 }, sampleVacancy), 90);
  assert.deepEqual(rankCandidatesForVacancy(m2, sampleVacancy).map(({ candidate }) => candidate), [carolina, maria, juan]);
});

test("score breakdown explains every point and adds up to the score", () => {
  for (const candidate of sampleCandidates) {
    const breakdown = explainCandidateScore(candidate, sampleVacancy);
    assert.equal(breakdown.total, calculateCandidateScore(candidate, sampleVacancy));
    assert.equal(breakdown.components.reduce((sum, part) => sum + part.maxPoints, 0), 100);
    for (const part of breakdown.components) {
      assert.ok(part.reason.length > 0);
      assert.ok(part.points >= 0 && part.points <= part.maxPoints);
    }
  }
  const juanSkills = explainCandidateScore(juan, sampleVacancy).components[0]!;
  assert.match(juanSkills.reason, /missing TypeScript, Node\.js/);
});

test("aggregations handle empty inputs, counts, skills and fill rates", () => {
  assert.equal(Object.keys(groupCandidatesBySeniority([])).length, 5);
  assert.deepEqual(groupCandidatesBySeniority(m2).Senior, [carolina]);
  assert.deepEqual(countCandidatesByStatus(m2), { Active: 3, "In process": 0, Hired: 0, Inactive: 0 });
  assert.equal(calculateAverageSalary(m2), 4500);
  assert.equal(calculateAverageSalary([]), 0);
  assert.deepEqual(findTopSkills(m2, 2), [{ skill: "Node.js", count: 2 }, { skill: "PostgreSQL", count: 2 }]);
  assert.deepEqual(findTopSkills([], 5), []);
  const process = (stage: SelectionProcess["stage"]): SelectionProcess => ({
    id: stage, candidateId: maria.id, vacancyId: sampleVacancy.id, stage,
    score: 80, notes: "", createdAt: new Date(), updatedAt: new Date(),
  });
  assert.equal(calculateVacancyFillRate([process("Hired"), process("Rejected"), process("Offer")]), 33.33);
  assert.equal(calculateVacancyFillRate([]), 0);
});

test("validations enforce candidate and vacancy business rules", () => {
  assert.deepEqual(validateCandidate(maria), { valid: true, errors: [] });
  assert.deepEqual(validateVacancy(sampleVacancy), { valid: true, errors: [] });
  assert.equal(isValidEmail("a@b.co"), true);
  assert.equal(isValidEmail("a@b"), false);
  assert.equal(validateCandidate({ ...maria, email: "invalid", phone: " ", skills: [], yearsOfExperience: 51, currentSalary: 0, expectedSalary: 0 }).errors.length, 6);
  assert.equal(validateVacancy({ ...sampleVacancy, requiredSkills: [], minYearsExperience: -1, maxYearsExperience: -2, salaryRangeMin: 0, salaryRangeMax: -1 }).errors.length, 5);
});
