# `uis` folder

This folder contains **all projects with a user interface** for the cross-functional AI Engineering company project — for example: a public website, admin dashboard frontend, ecommerce UI, customer portals, Streamlit/Gradio app or other frontend-only tools.

The two main projects stored here are:

- **`website`** — the company's public-facing web presence.
- **`backoffice`** — the internal admin application. This is the ideal place to develop multiple solutions within a single project: authentication, people management, operations management, internal communication, and other back-office capabilities.

Organize `uis/` by **different concerns** — each subfolder covers a distinct area of the company (for example, public web vs internal operations) and includes its own technical and functional documentation.

- **Main purpose**: to centralize in a single place all frontend applications that support the company's use cases.
- **Recommendation**: document in this file (or in sub-READMEs) the applications you add, their objective, the technology used, and how to run them.

## Applications in this monorepo (Nexova Solutions)

| Folder | Status | Objective | Tech | Docs |
| --- | --- | --- | --- | --- |
| `website/` | Exists | Public corporate website (home on `/`) built from reusable React components | Next.js, React, TypeScript, Tailwind | [README](./website/README.md) |
| `backoffice/` | Exists | Internal company app with its own sidebar layout, entry view on `/`. First area: Talent Selection, showing the Milestone 2 domain logic on screen | Next.js, React, TypeScript, Tailwind | [README](./backoffice/README.md) |
| `talent-pipeline-tracker/` | Exists | Candidate pipeline tool for the Talent Selection consultants, built on the 4Geeks Talent Tracker API | Next.js, React, TypeScript, Tailwind | [README](./talent-pipeline-tracker/README.md) |

New internal features go into `backoffice/`. Domain types and logic shared by these apps live in [`packages/shared`](../packages/shared/README.md). Do not create another public site or a second internal app next to these.

> _Estas instrucciones también están disponibles en [español](./README.es.md)._
