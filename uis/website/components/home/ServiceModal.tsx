"use client";

import { useEffect, useRef } from "react";
import type { Service } from "@/content/site";
import { ButtonLink } from "@/components/ui/ButtonLink";
import { Icon } from "@/components/ui/Icon";

interface ServiceModalProps {
  service: Service | null;
  onClose: () => void;
}

/** Native <dialog>: focus trap, Escape to close and the backdrop come from the browser. */
export function ServiceModal({ service, onClose }: ServiceModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (service && !dialog.open) dialog.showModal();
    if (!service && dialog.open) dialog.close();
  }, [service]);

  return (
    <dialog
      ref={dialogRef}
      onClose={onClose}
      onClick={(event) => event.target === dialogRef.current && onClose()}
      aria-labelledby="service-modal-title"
      className="m-auto w-[calc(100%-2rem)] max-w-lg rounded-3xl border border-slate-800 bg-slate-900 p-8 text-slate-100 shadow-2xl backdrop:bg-slate-950/80 backdrop:backdrop-blur-md"
    >
      {service && (
        <div className="relative">
          <button
            type="button"
            onClick={onClose}
            className="absolute -top-2 -right-2 p-2 text-slate-400 hover:text-white"
            aria-label="Close"
          >
            <Icon name="close" className="h-5 w-5" />
          </button>
          <span className="text-xs font-semibold text-blue-400 uppercase tracking-wider">{service.detail.badge}</span>
          <h3 id="service-modal-title" className="text-2xl font-heading font-bold text-white mt-2 mb-4 pr-8">
            {service.detail.title}
          </h3>
          <p className="text-slate-300 text-sm leading-relaxed mb-6 font-light">{service.detail.description}</p>
          <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">Key Highlights:</h4>
          <ul className="space-y-2 text-xs text-slate-300">
            {service.detail.highlights.map((point) => (
              <li key={point} className="flex items-start gap-2">
                <Icon name="check" className="h-3.5 w-3.5 mt-0.5 shrink-0 text-blue-400" /> {point}
              </li>
            ))}
          </ul>
          <div className="mt-8 pt-6 border-t border-slate-800 flex gap-4">
            <ButtonLink href={`/application?service=${service.id}`} size="sm" className="flex-1">
              Contact Us About This Service
            </ButtonLink>
            <button
              type="button"
              onClick={onClose}
              className="px-5 py-3 rounded-xl text-sm font-semibold text-slate-400 hover:text-white bg-slate-800 transition-all"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
