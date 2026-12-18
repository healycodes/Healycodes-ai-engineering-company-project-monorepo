interface SectionHeadingProps {
  eyebrow?: string;
  title: string;
  description?: string;
  align?: "center" | "left";
}

export function SectionHeading({ eyebrow, title, description, align = "center" }: SectionHeadingProps) {
  return (
    <div className={align === "center" ? "text-center max-w-3xl mx-auto mb-16" : "mb-16"}>
      {eyebrow && <span className="text-blue-400 font-semibold text-xs uppercase tracking-widest">{eyebrow}</span>}
      <h2 className={`text-3xl font-heading font-bold text-white tracking-tight sm:text-4xl ${eyebrow ? "mt-2" : ""}`}>
        {title}
      </h2>
      {description && <p className="mt-4 text-slate-400 font-light">{description}</p>}
    </div>
  );
}
