---
description: Conventions for the Nexova public website in uis/website (static HTML, brand and copy from BRIEFING.md, SEO and accessibility).
scope: file-pattern
alwaysApply: false
globs:
  - "uis/website/**"
---

# Rule: public website

**Scope:** file-pattern. Applies when you read or change files under `uis/website/`.

The website is owned by Marketing (Carmen Ruiz). The briefing asks for a fast, accessible site with SEO/GEO optimisation and schema.org markup that reflects Nexova's current positioning.

## Must

- Take every company fact from `BRIEFING.md` and `memory-bank/productContext.md`: founded 2011, Valencia (Spain) and Miami (US), 120 employees, three business lines (headhunting, support outsourcing, corporate training), clients in technology, retail and financial services.
- Keep the home page at `index.html` (route `/`) and use relative links and asset paths, so the site works from any static host.
- Keep the schema.org JSON-LD in `index.html` valid and consistent with the visible content when you change company details.
- Meet basic accessibility: one `h1` per page, labels on every form field, `alt` text on meaningful images, `aria-label` on icon-only links and buttons, visible focus states, enough colour contrast.
- Keep form validation in `validation.js` and keep its error messages next to the matching field.
- Check the change in a browser (`cd uis/website && python3 -m http.server 8080`) on `/` and `/application.html`, with no console errors.

## Must not

- Invent clients, testimonials, statistics, prices or delivery times. Use only figures from `BRIEFING.md` or `memory-bank/productContext.md` (for example the hiring SLA of 5, 6 or 8 weeks), or text the developer has approved.
- Put internal tools, staff-only screens or admin features in the public site. Those belong in `uis/backoffice/`.
- Add a framework, a build step or a package manager without the developer's confirmation. Moving off the Tailwind Play CDN is a planned, separate task.
