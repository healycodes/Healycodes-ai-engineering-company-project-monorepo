# Nexova Solutions — public website

Public corporate website for **Nexova Solutions**, owned by Marketing and Communications (Carmen Ruiz). Company facts and positioning come from [`BRIEFING.md`](../../BRIEFING.md).

## Pages

| File | Route | Purpose |
| --- | --- | --- |
| `index.html` | `/` | Home: business lines, testimonials, insights, about, call to action |
| `application.html` | `/application.html` | Contact / service request form for prospective clients |
| `validation.js` | — | Client-side validation for the form in `application.html` (no backend yet: on success it only shows a confirmation and resets the form) |
| `styles.css` | — | Small global overrides on top of Tailwind |

## Tech

Static HTML, no build step:

- Tailwind CSS from the Play CDN (`cdn.tailwindcss.com`), configured inline in each page
- Google Fonts (Inter, Plus Jakarta Sans) and Font Awesome 6 from CDN
- Vanilla JavaScript
- schema.org JSON-LD (`EmploymentAgency`) in `index.html`

All internal links and assets use relative paths, so the folder can be served from any static host.

## Run it locally

```bash
cd uis/website
python3 -m http.server 8080
```

Open http://localhost:8080 (in Codespaces, open the forwarded port 8080).

## Known gaps

- The testimonials (client names, companies and quotes) and the "98% candidate retention rate" figure are placeholders. They are not in `BRIEFING.md` and must be replaced with approved content before the site goes live.
- The Talent Selection card says "4-week average placement timeframe". Nexova's published hiring SLA is 5 weeks (specialised technical), 6 weeks (managerial) and 8 weeks (executive) on average, so this claim must be corrected.
- The Tailwind Play CDN is meant for prototyping. A production build (Tailwind CLI) is part of the website redesign.
- The contact form does not send data anywhere yet. When a backend exists, it will post to the company API in `services/`.

History: this site was first created at the repository root and moved here so the public site lives where the monorepo template expects it.
