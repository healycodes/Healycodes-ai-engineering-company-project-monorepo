import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { AboutSection } from "@/components/home/AboutSection";
import { ContactCta } from "@/components/home/ContactCta";
import { Hero } from "@/components/home/Hero";
import { InsightsSection } from "@/components/home/InsightsSection";
import { ServicesSection } from "@/components/home/ServicesSection";
import { TestimonialsSection } from "@/components/home/TestimonialsSection";
import { organizationJsonLd } from "@/lib/structured-data";

export default function HomePage() {
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(organizationJsonLd()).replace(/</g, "\\u003c") }}
      />
      <SiteHeader />
      <main className="pt-20">
        <Hero />
        <ServicesSection />
        <TestimonialsSection />
        <InsightsSection />
        <AboutSection />
        <ContactCta />
      </main>
      <SiteFooter />
    </>
  );
}
