"use client";

import { useState } from "react";
import { services, type Service } from "@/content/site";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { ServiceCard } from "./ServiceCard";
import { ServiceModal } from "./ServiceModal";

export function ServicesSection() {
  const [selected, setSelected] = useState<Service | null>(null);

  return (
    <section id="services" className="py-24 bg-slate-900/40 border-t border-b border-slate-800/60 scroll-mt-14">
      <Container>
        <SectionHeading
          title="Our Business Solutions"
          description="Click any business line to explore detailed technical capabilities."
        />
        <div className="grid md:grid-cols-3 gap-8">
          {services.map((service) => (
            <ServiceCard key={service.id} service={service} onOpen={setSelected} />
          ))}
        </div>
      </Container>
      <ServiceModal service={selected} onClose={() => setSelected(null)} />
    </section>
  );
}
