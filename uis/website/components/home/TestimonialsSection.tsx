import { testimonials } from "@/content/site";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { TestimonialCard } from "./TestimonialCard";

export function TestimonialsSection() {
  return (
    <section id="testimonials" className="py-24 relative scroll-mt-14">
      <Container>
        <SectionHeading
          eyebrow="Client Success"
          title="Trusted by Industry Leaders"
          description="See how Nexova Solutions transforms hiring and support operations."
        />
        <div className="grid md:grid-cols-3 gap-8">
          {testimonials.map((testimonial) => (
            <TestimonialCard key={testimonial.name} testimonial={testimonial} />
          ))}
        </div>
      </Container>
    </section>
  );
}
