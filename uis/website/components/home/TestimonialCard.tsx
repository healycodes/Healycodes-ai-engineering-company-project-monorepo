import Image from "next/image";
import type { Testimonial } from "@/content/site";
import { Star } from "@/components/ui/Icon";

export function TestimonialCard({ testimonial }: { testimonial: Testimonial }) {
  return (
    <figure className="p-8 rounded-3xl bg-slate-900/50 border border-slate-800/80 flex flex-col justify-between">
      <div>
        <div className="flex text-amber-400 gap-1 mb-4" role="img" aria-label="5 out of 5 stars">
          {Array.from({ length: 5 }, (_, index) => (
            <Star key={index} className="h-4 w-4" />
          ))}
        </div>
        <blockquote className="text-slate-300 text-sm leading-relaxed italic font-light">“{testimonial.quote}”</blockquote>
      </div>
      <figcaption className="flex items-center gap-4 mt-8 pt-6 border-t border-slate-800/60">
        <Image
          src={testimonial.photo}
          alt={testimonial.name}
          width={48}
          height={48}
          className="w-12 h-12 rounded-full object-cover ring-2 ring-blue-500/30"
        />
        <div>
          <p className="text-white font-heading font-semibold text-sm">{testimonial.name}</p>
          <p className="text-slate-400 text-xs">{testimonial.role}</p>
        </div>
      </figcaption>
    </figure>
  );
}
