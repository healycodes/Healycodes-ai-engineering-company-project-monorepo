import { ButtonLink } from "@/components/ui/ButtonLink";
import { Container } from "@/components/ui/Container";

export function ContactCta() {
  return (
    <section className="py-20 bg-gradient-to-b from-slate-900/50 to-slate-950 border-t border-slate-800/80">
      <Container size="narrow" className="text-center">
        <div className="p-8 sm:p-12 rounded-3xl bg-slate-900/80 border border-slate-800 shadow-2xl relative overflow-hidden">
          <div className="absolute -right-20 -bottom-20 w-64 h-64 bg-blue-600/10 rounded-full blur-3xl pointer-events-none" />
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 mb-6">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" /> Consultants Available Now
          </span>
          <h2 className="text-3xl font-heading font-bold text-white">Ready to Elevate Your Team?</h2>
          <p className="mt-4 text-slate-400 text-sm font-light max-w-xl mx-auto">
            Get in touch with our team in Valencia or Miami to discuss talent selection, outsourcing, or leadership training.
          </p>
          <div className="mt-8">
            <ButtonLink href="/application" withArrow>
              Contact Us
            </ButtonLink>
          </div>
        </div>
      </Container>
    </section>
  );
}
