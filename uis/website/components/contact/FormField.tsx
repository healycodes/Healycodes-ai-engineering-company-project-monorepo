import type { ReactNode } from "react";

interface FormFieldProps {
  id: string;
  label: string;
  required?: boolean;
  error?: string;
  children: ReactNode;
}

export const inputClass = (hasError: boolean) =>
  `w-full bg-slate-950 border rounded-xl px-4 py-3 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors ${
    hasError ? "border-rose-500" : "border-slate-800"
  }`;

/** Label, control and error message, with the error next to its field. */
export function FormField({ id, label, required = false, error, children }: FormFieldProps) {
  return (
    <div>
      <label htmlFor={id} className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
        {label}
        {required && " *"}
      </label>
      {children}
      {error && (
        <p id={`${id}-error`} className="text-rose-400 text-xs mt-1.5" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
