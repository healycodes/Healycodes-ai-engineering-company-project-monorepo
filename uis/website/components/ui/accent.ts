import type { Accent } from "@/content/site";

/** Full Tailwind class names per accent, so the compiler can see them. */
export const accentText: Record<Accent, string> = {
  blue: "text-blue-400",
  indigo: "text-indigo-400",
  sky: "text-sky-400",
};

export const accentIconTile: Record<Accent, string> = {
  blue: "bg-blue-500/10 text-blue-400 group-hover:bg-blue-600 group-hover:text-white",
  indigo: "bg-indigo-500/10 text-indigo-400 group-hover:bg-indigo-600 group-hover:text-white",
  sky: "bg-sky-500/10 text-sky-400 group-hover:bg-sky-600 group-hover:text-white",
};
