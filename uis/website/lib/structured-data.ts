import { company, services } from "@/content/site";

/** schema.org EmploymentAgency, built from the same content as the visible page. */
export function organizationJsonLd() {
  return {
    "@context": "https://schema.org",
    "@type": "EmploymentAgency",
    name: company.name,
    url: company.url,
    logo: `${company.url}/logo.png`,
    foundingDate: String(company.founded),
    founder: { "@type": "Person", name: company.founder },
    numberOfEmployees: { "@type": "QuantitativeValue", value: company.employees },
    description:
      "Executive search, customer support outsourcing, and corporate leadership training for mid-sized technology, retail, and financial services companies.",
    knowsAbout: services.map((service) => service.detail.title),
    address: [
      { "@type": "PostalAddress", addressLocality: "Valencia", addressCountry: "ES" },
      { "@type": "PostalAddress", addressLocality: "Miami", addressRegion: "FL", addressCountry: "US" },
    ],
  };
}
