import Link from "next/link";
import type { ReactNode } from "react";
import { Icon } from "./Icon";

type Variant = "primary" | "secondary" | "pill";

interface ButtonLinkProps {
  href: string;
  children: ReactNode;
  variant?: Variant;
  size?: "md" | "sm";
  withArrow?: boolean;
  className?: string;
}

const variants: Record<Variant, string> = {
  primary:
    "rounded-xl font-heading font-bold text-white bg-blue-600 hover:bg-blue-500 shadow-xl shadow-blue-600/30 hover:-translate-y-0.5",
  secondary:
    "rounded-xl font-heading font-bold text-slate-300 bg-slate-900 hover:bg-slate-800 border border-slate-800",
  pill:
    "px-3.5 py-1.5 rounded-full font-heading text-xs font-semibold text-white bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 shadow-md shadow-blue-500/20",
};

const sizes = {
  md: "px-8 py-4 text-base",
  sm: "px-4 py-3 text-sm",
};

export function ButtonLink({
  href, children, variant = "primary", size = "md", withArrow = false, className = "",
}: ButtonLinkProps) {
  const sizing = variant === "pill" ? "" : sizes[size];
  return (
    <Link
      href={href}
      className={`inline-flex items-center justify-center gap-2 transition-all ${sizing} ${variants[variant]} ${className}`}
    >
      {children}
      {withArrow && <Icon name="arrowRight" className={variant === "pill" ? "h-3 w-3" : "h-3.5 w-3.5"} />}
    </Link>
  );
}
