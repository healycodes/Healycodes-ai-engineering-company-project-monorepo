---
description: Conventions for the Nexova public website in uis/website (Next.js + TypeScript, brand and copy from BRIEFING.md, SEO and accessibility).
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
- Keep all copy and company facts in `content/site.ts`. Components render it and do not hard-code facts.
- Build pages from the reusable components in `components/` (`ui/`, `layout/`, `home/`, `contact/`). Add a component instead of copying markup between pages.
- Keep the home page at `app/page.tsx` (route `/`) and the contact form at `app/application/page.tsx` (route `/application`). Keep the redirects from the old `.html` routes in `next.config.ts`.
- Keep the schema.org JSON-LD (`lib/structured-data.ts`) consistent with the visible content when you change company details.
- Meet basic accessibility: one `h1` per page, labels on every form field, `alt` text on meaningful images, `aria-label` on icon-only links and buttons, visible focus states, enough colour contrast.
- Keep form rules in `lib/contact-validation.ts`, reuse domain rules from `@repo/shared-types` (for example `isValidEmail`), and show each error next to its field.
- Keep pages statically rendered unless a feature needs the server.
- Run `npm run lint`, `npm run typecheck` and `npm run build`, then check `/` and `/application` in a browser with no console errors.

## Must not

- Invent clients, testimonials, statistics, prices or delivery times. Use only figures from `BRIEFING.md` or `memory-bank/productContext.md` (for example the hiring SLA of 5, 6 or 8 weeks), or text the developer has approved.
- Put internal tools, staff-only screens or admin features in the public site. Those belong in `uis/backoffice/`.
- Add or upgrade a dependency, or change the pinned Next.js and React versions, without the developer's confirmation.
- Load scripts or styles from a CDN. Fonts go through `next/font`, icons are inline SVG.
