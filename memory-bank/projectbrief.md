# Project Brief

Last updated: 2026-12-03

The foundation of the memory bank: who the company is, what problem this project solves and what success looks like. Source: [`BRIEFING.md`](../BRIEFING.md). If this file and `BRIEFING.md` disagree, `BRIEFING.md` wins and this file must be corrected.

## The company

**Nexova Solutions** is a human resources consulting and talent acquisition firm.

- Founded in 2011. Headquarters in Valencia, Spain, with an expansion office in Miami, Florida.
- 120 employees, about 8 million USD in annual revenue.
- CEO and founder: Laura Mendoza. CTO: Sergio Molina (team of six).
- Clients are mid-sized companies, mostly in technology, retail and financial services, that outsource part or all of their talent management.

Three business lines, each contracted independently:

1. **Executive and mid-management headhunting**: the core business and main revenue source, run by Talent Selection Operations (Javier Almeida, 40 selection consultants).
2. **Customer support team outsourcing**: dedicated support agents working under the client's brand (Roberto Díaz, 30 agents).
3. **Corporate training** in soft skills and leadership (Elena Vargas, team of 12).

## The problem

Nexova is good at finding, training and supporting talent, but it runs on manual work and disconnected tools:

- Consultants read 30 to 80 CVs by hand for every search, and candidate-to-vacancy matching relies on intuition.
- Clients have no visibility into their recruitment processes and phone in to ask for status.
- Support resolves incidents in 48 hours on average against a committed 24-hour SLA, with no knowledge base.
- The training catalogue is a quarterly PDF, and enrolment runs through a Google Form and a spreadsheet.
- Sales loses deals because follow-up falls through the cracks, and only 40% of the team updates the CRM.
- Leadership decides with data that is a week old: each department head spends 4 to 8 hours a week on a manual PDF report.
- The tech estate (HubSpot, legacy Zendesk, a home-built ATS from the 2010s, Google Workspace, spreadsheets) has no telemetry, no centralised logging and manual deployments.

Automated, data-driven platforms are starting to compete directly with Nexova, so the window to respond is limited.

## Project objective

Build, in this one monorepo, the systems, automations and AI tools that let Nexova do what it already does well, faster, at greater scale and with far less manual effort. AI is the competitive advantage, not a side feature.

### Primary focus (chosen by the developer, see [`company-choice.md`](../company-choice.md))

**Talent Selection**: an AI-assisted selection pipeline with

- automatic CV scoring and ranking, with an explanation for every ranking;
- natural-language search over the candidate database (for example "B2B sales experience and C1 English");
- a Candidate Matching Agent that compares candidates against open vacancies and explains each match, so the recruiter makes the final decision.

Customer Support (a first-line support chatbot over a knowledge base) is the second department of interest.

### Wider roadmap from the briefing

| Department | Owner | What they need |
| --- | --- | --- |
| Talent Selection | Javier Almeida | CV scoring and ranking, RAG search over candidates, candidate portal with real-time status, automatic status emails |
| Customer Support | Roberto Díaz | Support chatbot resolving 40% of queries without a human, knowledge base with semantic search, real-time dashboard, ticket sentiment analysis |
| Corporate Training | Elena Vargas | Searchable catalogue with online enrolment, programme recommendations, learner portal, training advisory chatbot |
| Sales | Marcos Ibáñez / Megan Clarke (see open questions in `progress.md`) | Pipeline dashboard, prospecting sequence automation, inactive-deal alerts, proposal-angle agent |
| Marketing | Carmen Ruiz | Website redesign with SEO/GEO and schema.org, AI content pipeline, marketing metrics dashboard |
| Human Resources | Patricia Solís | Internal HR portal, automated onboarding, HR KPI dashboard, HR policy agent |
| Technology | Sergio Molina | Telemetry and logging, data pipeline feeding all dashboards, monitoring with alerts, engineering documentation agent |
| Executive | Laura Mendoza | Real-time executive dashboard, automatic weekly report, threshold alerts, natural-language assistant |

## What success looks like

- Consultants spend their time on candidates and clients instead of manual screening.
- Every AI ranking or recommendation can be explained to a consultant or a client.
- Support moves from a 48-hour average resolution towards the 24-hour SLA.
- Leadership sees current data instead of week-old PDFs.
- The codebase stays coherent as it grows: one company, one monorepo, each concern in its mapped folder.
