import Image from "next/image";
import type { Insight } from "@/content/site";
import { accentText } from "@/components/ui/accent";

export function InsightCard({ insight }: { insight: Insight }) {
  return (
    <article className="bg-slate-900/60 border border-slate-800/80 rounded-3xl overflow-hidden hover:border-blue-500/40 transition-all duration-300 group">
      <div className="overflow-hidden">
        <Image
          src={insight.image}
          alt={insight.imageAlt}
          width={600}
          height={320}
          className="w-full h-48 object-cover group-hover:scale-105 transition-transform duration-500"
        />
      </div>
      <div className="p-6">
        <span className={`text-xs font-semibold ${accentText[insight.accent]}`}>{insight.category}</span>
        <h3 className="text-lg font-heading font-bold text-white mt-2 mb-3 group-hover:text-blue-400 transition-colors">
          {insight.title}
        </h3>
        <p className="text-slate-400 text-xs leading-relaxed font-light mb-4">{insight.excerpt}</p>
        <span className="text-xs text-slate-500">
          {insight.date} • {insight.readTime}
        </span>
      </div>
    </article>
  );
}
