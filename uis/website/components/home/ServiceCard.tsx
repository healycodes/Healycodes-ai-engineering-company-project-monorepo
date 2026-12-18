import type { Service } from "@/content/site";
import { Icon } from "@/components/ui/Icon";
import { accentIconTile, accentText } from "@/components/ui/accent";

interface ServiceCardProps {
  service: Service;
  onOpen: (service: Service) => void;
}

export function ServiceCard({ service, onOpen }: ServiceCardProps) {
  return (
    <button
      type="button"
      onClick={() => onOpen(service)}
      aria-haspopup="dialog"
      className="text-left p-8 rounded-3xl bg-slate-900/60 border border-slate-800/80 hover:border-blue-500/50 transition-all duration-300 group hover:-translate-y-1"
    >
      <div className={`w-14 h-14 rounded-2xl flex items-center justify-center mb-6 transition-all shadow-lg ${accentIconTile[service.accent]}`}>
        <Icon name={service.icon} className="h-7 w-7" />
      </div>
      <h3 className="text-xl font-heading font-bold text-white mb-3">{service.name}</h3>
      <p className="text-slate-400 leading-relaxed font-light text-sm mb-4">{service.summary}</p>
      <span className={`text-xs font-semibold flex items-center gap-1 group-hover:underline ${accentText[service.accent]}`}>
        Learn Details & Requirements <Icon name="chevronRight" className="h-3 w-3" />
      </span>
    </button>
  );
}
