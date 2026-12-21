# Nexova Solutions — public website

Public corporate website for **Nexova Solutions**, owned by Marketing and Communications (Carmen Ruiz). Company facts and positioning come from [`BRIEFING.md`](../../BRIEFING.md) and [`memory-bank/productContext.md`](../../memory-bank/productContext.md).

## Routes

| Route | File | Purpose |
| --- | --- | --- |
| `/` | `app/page.tsx` | Home: hero, business lines (with detail dialog), testimonials, insights, about, call to action. Includes schema.org `EmploymentAgency` JSON-LD |
| `/application` | `app/application/page.tsx` | Contact / service request form. `?service=talent` (or `support`, `training`) preselects the service |
| `/application.html`, `/index.html` | `next.config.ts` | Permanent redirects from the old static pages |

## Tech

- Next.js 16.3.7 (App Router, Turbopack), React 19.2.8, TypeScript 5, Tailwind CSS 4, ESLint 9. Same pinned versions as `uis/talent-pipeline-tracker`.
- Fonts with `next/font` (Inter, Plus Jakarta Sans). Icons are inline SVG (`components/ui/Icon.tsx`), so there is no Font Awesome or Tailwind CDN any more.
- Remote images through `next/image` (Unsplash only, see `images.remotePatterns`).
- Imports `@repo/shared-types` from [`packages/shared`](../../packages/shared/README.md) (the form uses the domain `isValidEmail` rule).
- Every page is prerendered as static HTML.

## Structure

```
app/                 routes, root layout, globals.css, icon.svg
components/
  layout/            SiteHeader (menu), SiteFooter, Logo
  home/              Hero, ServicesSection, ServiceCard, ServiceModal, Testimonial*, Insight*, AboutSection, StatCard, ContactCta
  contact/           ContactForm, FormField
  ui/                Container, ButtonLink, SectionHeading, Icon, accent classes
content/site.ts      all copy and company facts in one typed file
lib/                 contact-validation.ts (form rules), structured-data.ts (JSON-LD)
```

To change copy, edit `content/site.ts`. Components only render it.

## Run it locally

```bash
cd uis/website
npm ci
npm run dev        # http://localhost:3000
```

## Checks

```bash
npm run lint
npm run typecheck
npm run build
```

Then open `/` and `/application` and confirm the browser console has no errors.

## Known gaps

- The testimonials (client names, companies, quotes and photos) are placeholders. They are not in `BRIEFING.md` and must be replaced with approved content before the site goes live. They are marked `PLACEHOLDER` in `content/site.ts`.
- The contact form validates input but does not send it anywhere yet. When `services/api` exists, it will post there.
- Social links in the footer point to `#` until the real profile URLs are confirmed.

History: the site began as static HTML at the repository root, was moved to `uis/website/`, then rebuilt in Next.js with the same design and content. The "4-week average placement" and "98% retention" claims were replaced with the published hiring SLA and service terms from `productContext.md`.
