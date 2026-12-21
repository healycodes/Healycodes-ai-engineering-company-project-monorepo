import { insights } from "@/content/site";
import { Container } from "@/components/ui/Container";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { InsightCard } from "./InsightCard";

export function InsightsSection() {
  return (
    <section id="blog" className="py-24 bg-slate-900/40 border-t border-b border-slate-800/60 scroll-mt-14">
      <Container>
        <SectionHeading eyebrow="Thought Leadership" title="Latest HR & Talent Insights" align="left" />
        <div className="grid md:grid-cols-3 gap-8">
          {insights.map((insight) => (
            <InsightCard key={insight.title} insight={insight} />
          ))}
        </div>
      </Container>
    </section>
  );
}
