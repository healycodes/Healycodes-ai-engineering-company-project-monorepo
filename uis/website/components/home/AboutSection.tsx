import { company, stats } from "@/content/site";
import { Container } from "@/components/ui/Container";
import { StatCard } from "./StatCard";

export function AboutSection() {
  return (
    <section id="about" className="py-24 scroll-mt-14">
      <Container>
        <div className="grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <span className="text-blue-400 font-semibold text-xs uppercase tracking-widest">Leadership & Vision</span>
            <h2 className="text-3xl font-heading font-bold text-white mt-2 mb-6">Founded by {company.founder}</h2>
            <p className="text-slate-300 mb-4 leading-relaxed font-light text-sm">
              Established in {company.founded} in Valencia, Spain, {company.name} has transformed from a boutique
              consultancy into a {company.employees}-person regional leader with an expansion office in Miami, Florida.
            </p>
            <p className="text-slate-400 leading-relaxed font-light text-sm">
              Finding, training, and retaining talent is complex. We eliminate operational friction for mid-sized
              businesses so they can focus on what they do best.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            {stats.map((stat) => (
              <StatCard key={stat.label} {...stat} />
            ))}
          </div>
        </div>
      </Container>
    </section>
  );
}
