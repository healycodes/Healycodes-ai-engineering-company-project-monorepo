import { company, yearsInBusiness } from "@/content/site";
import { ButtonLink } from "@/components/ui/ButtonLink";
import { Container } from "@/components/ui/Container";
import { Icon } from "@/components/ui/Icon";

export function Hero() {
  return (
    <section className="relative overflow-hidden py-24 lg:py-32">
      <div className="absolute -top-40 -right-40 w-96 h-96 bg-blue-600/20 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute top-60 -left-40 w-96 h-96 bg-indigo-600/20 rounded-full blur-3xl pointer-events-none" />

      <Container className="relative z-10 text-center">
        <span className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full text-xs font-semibold bg-blue-500/10 text-blue-400 border border-blue-500/20 mb-8">
          <Icon name="sparkles" className="h-3.5 w-3.5" /> {company.hubs.join(" • ")} • Founded {company.founded}
        </span>
        <h1 className="text-4xl sm:text-6xl lg:text-7xl font-heading font-extrabold tracking-tight text-white max-w-4xl mx-auto leading-[1.15]">
          Transforming Talent with{" "}
          <span className="bg-clip-text text-transparent bg-gradient-to-r from-blue-400 via-indigo-300 to-sky-400">
            Modern Intelligence
          </span>
        </h1>
        <p className="mt-6 text-lg sm:text-xl text-slate-400 max-w-2xl mx-auto leading-relaxed font-light">
          Over {yearsInBusiness} years empowering mid-sized tech, retail, and financial services firms with executive
          headhunting, dedicated support teams, and leadership development.
        </p>
        <div className="mt-10 flex flex-col sm:flex-row items-center justify-center gap-4">
          <ButtonLink href="/application" withArrow className="w-full sm:w-auto">
            Contact Us
          </ButtonLink>
          <ButtonLink href="#services" variant="secondary" className="w-full sm:w-auto">
            Explore Services
          </ButtonLink>
        </div>
      </Container>
    </section>
  );
}
