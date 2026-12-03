# Product Context

Last updated: 2026-12-03

Who uses what we build, the business rules features must respect, and the domain vocabulary. Read this before designing any feature, prompt or agent.

Sources: [`BRIEFING.md`](../BRIEFING.md) and the Nexova reference documents in the course syllabus ([`content/contexts/00-general-contexts/nexova`](https://github.com/4GeeksAcademy/ai-engineering-syllabus/tree/main/content/contexts/00-general-contexts/nexova): hiring process SLA, service lines, pricing model, objection handling).

## Users

| User | Team size | Works in | Needs from us |
| --- | --- | --- | --- |
| Selection consultants (Talent Selection) | 40 | ATS, email, CVs | Ranked and explained candidate shortlists, fast search, pipeline status in one place |
| Client companies (hiring managers) | external | Phone and email today | Real-time status of their searches without calling Nexova |
| Candidates | external | Email | Clear status updates on their applications |
| Support agents and supervisors | 30 | Phone, email, web chat, a shared Word document | Knowledge base, first-line chatbot, backlog and workload visibility |
| Training team and learners | 12 + client staff | PDF catalogue, Google Form, spreadsheet | Searchable catalogue, enrolment, progress tracking |
| Sales (account managers and SDRs) | 18 | HubSpot, LinkedIn, Excel | Pipeline view, follow-up automation, deal alerts |
| Marketing | small team | Website, LinkedIn, newsletter, blog | A fast, accessible website and conversion metrics |
| HR (internal) | 4 | Email, spreadsheets, Google Forms | HR portal, onboarding checklists, KPIs |
| CEO | 1 | Weekly PDF reports | Live KPIs and a weekly report generated automatically |

## Business rules features must respect

### Talent Selection

- Committed average delivery times from briefing to shortlist:
  - Executive (C-level, VP): 8 weeks, shortlist of 3.
  - Managerial (director, manager): 6 weeks, shortlist of 3 to 4.
  - Specialised technical: 5 weeks, shortlist of 3.
- These are averages, not contractual guarantees, unless a contract says otherwise. No delivery time is guaranteed for searches with very restrictive geographic requirements.
- **Escalation:** if an executive search has presented no qualified candidate after 4 weeks, the consultant escalates to Javier Almeida and proactively sends the client an action plan.
- If the client rejects the whole shortlist and gives specific feedback, Nexova runs one additional search round at no cost.
- Nexova never runs searches for two direct competitors in the same selection process at the same time, and past work with competitors is disclosed, never hidden.
- **AI decisions are advisory.** Scoring, ranking and matching must explain their reasoning, and a consultant makes the final decision. No candidate is discarded automatically without a human.

### Pricing (needed for reports, dashboards and the sales agent)

- Headhunting: 22% of the hired role's gross annual salary, billed 30% at search start, 30% at shortlist, 40% at hire. Free replacement if the hire leaves within 6 months for reasons attributable to the selection process. No discount below 22% without approval from Marcos Ibáñez. The 30/30/40 schedule only changes for clients with more than 2 years of relationship, with Finance approval.
- Support outsourcing: 1,800 to 2,400 USD per agent per month, minimum 5 agents and 6 months, early cancellation costs one month's fee.
- Training: 4-week programme from 3,500 USD, 8-week from 6,200 USD, 12-week from 8,900 USD, for groups of up to 15. Larger groups need a custom quote.

### Customer Support

- Committed SLA: 24-hour resolution. Current average: 48 hours.
- Target for the first-line chatbot: resolve 40% of queries without human intervention.

## Domain vocabulary

Selection pipeline values currently exist in two shapes. Keep each one exactly as its source defines it, and map between them in one place when they meet:

| Source | Statuses | Stages |
| --- | --- | --- |
| 4Geeks Talent Tracker API, used by `uis/talent-pipeline-tracker` (labels in `uis/talent-pipeline-tracker/lib/pipeline.ts`) | `received`, `in_progress`, `selected`, `discarded` | `pending`, `review`, `personal_interview`, `technical_interview`, `offer_presented` |
| Domain models in open PR #1 (`feature/domain-models`, not merged into `main`) | Candidate: `Active`, `In process`, `Hired`, `Inactive`. Vacancy: `Open`, `In progress`, `Closed`, `On hold` | `Screening`, `Interview`, `Technical test`, `Final interview`, `Offer`, `Rejected`, `Hired` |

Other terms: **search** (a recruitment process for one client vacancy), **shortlist** (the final candidates presented to the client), **placement** (a successful hire), **SDR** (sales development representative).

## Data sensitivity

CVs and candidate profiles are personal data, and Nexova is headquartered in the EU (Spain), so the engineering team treats candidate data under GDPR. This is an engineering assumption, not a statement from the briefing. In practice:

- Only synthetic or anonymised candidate data is committed to this repository.
- Personal data (names, emails, phone numbers, CV text) is not written to logs or sent to third-party services that are not approved.
