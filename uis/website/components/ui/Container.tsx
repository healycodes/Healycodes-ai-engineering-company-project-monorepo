import type { ReactNode } from "react";

interface ContainerProps {
  children: ReactNode;
  size?: "default" | "narrow" | "form";
  className?: string;
}

const widths = {
  default: "max-w-7xl",
  narrow: "max-w-4xl",
  form: "max-w-3xl",
};

export function Container({ children, size = "default", className = "" }: ContainerProps) {
  return <div className={`${widths[size]} mx-auto px-4 sm:px-6 lg:px-8 ${className}`}>{children}</div>;
}
