"use client";

import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { useState, type ChangeEvent, type FormEvent } from "react";
import { contactOptions } from "@/content/site";
import { Icon } from "@/components/ui/Icon";
import {
  emptyContactForm, validateContactForm, type ContactErrors, type ContactFormValues,
} from "@/lib/contact-validation";
import { FormField, inputClass } from "./FormField";

const serviceValues = contactOptions.services.map((option) => option.value);

export function ContactForm() {
  // A service card on the home page can preselect the service (?service=talent).
  const requested = useSearchParams().get("service") ?? "";
  const [values, setValues] = useState<ContactFormValues>({
    ...emptyContactForm,
    service: serviceValues.includes(requested) ? requested : "",
  });
  const [errors, setErrors] = useState<ContactErrors>({});
  const [sent, setSent] = useState(false);
  const [failed, setFailed] = useState(false);

  const update = (event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const { name, value } = event.target;
    const next = event.target instanceof HTMLInputElement && event.target.type === "checkbox" ? event.target.checked : value;
    setValues((current) => ({ ...current, [name]: next }));
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFailed(false);
    const form = event.currentTarget;
    let found: ContactErrors;
    try {
      found = validateContactForm(values);
    } catch {
      // Something unexpected stopped the check: tell the visitor and give a way forward.
      setSent(false);
      setFailed(true);
      return;
    }
    setErrors(found);
    if (Object.keys(found).length > 0) {
      setSent(false);
      // Move focus to the first field that needs fixing.
      const first = Object.keys(found)[0];
      requestAnimationFrame(() => form.querySelector<HTMLElement>(`#${first}`)?.focus());
      return;
    }
    // No backend yet: confirm and reset. It will post to services/api once that exists.
    setSent(true);
    setValues(emptyContactForm);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const describedBy = (field: keyof ContactFormValues) => (errors[field] ? `${field}-error` : undefined);

  return (
    <>
      {sent && (
        <div
          role="status"
          className="mb-8 p-6 bg-emerald-950/60 border border-emerald-500/40 rounded-2xl text-emerald-300 text-sm flex items-center gap-4"
        >
          <Icon name="checkCircle" className="h-7 w-7 shrink-0 text-emerald-400" />
          <div>
            <p className="font-bold text-white">Message Sent!</p>
            <p className="text-xs text-emerald-300 mt-1">
              Thank you for reaching out. Our team will review your message and reply via email shortly.
            </p>
          </div>
        </div>
      )}

      {failed && (
        <div
          role="alert"
          className="mb-8 p-6 bg-rose-950/60 border border-rose-500/40 rounded-2xl text-rose-300 text-sm"
        >
          <p className="font-bold text-white">We couldn&apos;t check your details</p>
          <p className="text-xs text-rose-300 mt-1">
            Please try again. If it keeps happening, <Link href="/" className="underline">go back to the home page</Link>{" "}
            and contact us another way.
          </p>
        </div>
      )}

      <form
        onSubmit={submit}
        noValidate
        className="bg-slate-900/60 border border-slate-800/80 rounded-3xl p-8 sm:p-10 space-y-6 shadow-2xl"
      >
        <FormField id="fullName" label="Full Name" required error={errors.fullName}>
          <input id="fullName" name="fullName" type="text" autoComplete="name" placeholder="e.g. Sarah Connor"
            value={values.fullName} onChange={update} aria-invalid={!!errors.fullName}
            aria-describedby={describedBy("fullName")} className={inputClass(!!errors.fullName)} />
        </FormField>

        <FormField id="email" label="Business Email" required error={errors.email}>
          <input id="email" name="email" type="email" autoComplete="email" placeholder="sarah@company.com"
            value={values.email} onChange={update} aria-invalid={!!errors.email}
            aria-describedby={describedBy("email")} className={inputClass(!!errors.email)} />
        </FormField>

        <FormField id="company" label="Company Name" required error={errors.company}>
          <input id="company" name="company" type="text" autoComplete="organization" placeholder="e.g. Acme Innovations"
            value={values.company} onChange={update} aria-invalid={!!errors.company}
            aria-describedby={describedBy("company")} className={inputClass(!!errors.company)} />
        </FormField>

        <FormField id="industry" label="Industry Sector" required error={errors.industry}>
          <select id="industry" name="industry" value={values.industry} onChange={update}
            aria-invalid={!!errors.industry} aria-describedby={describedBy("industry")}
            className={`${inputClass(!!errors.industry)} text-slate-300`}>
            <option value="">Select an industry...</option>
            {contactOptions.industries.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </FormField>

        <FormField id="service" label="Service Interest" required error={errors.service}>
          <select id="service" name="service" value={values.service} onChange={update}
            aria-invalid={!!errors.service} aria-describedby={describedBy("service")}
            className={`${inputClass(!!errors.service)} text-slate-300`}>
            <option value="">Select service interested in...</option>
            {contactOptions.services.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </FormField>

        <FormField id="notes" label="Message / Inquiry Details (Optional)">
          <textarea id="notes" name="notes" rows={4} placeholder="How can we assist your business?"
            value={values.notes} onChange={update} className={inputClass(false)} />
        </FormField>

        <div className="pt-2">
          <label htmlFor="terms" className="flex items-start gap-3 cursor-pointer">
            <input id="terms" name="terms" type="checkbox" checked={values.terms} onChange={update}
              aria-invalid={!!errors.terms} aria-describedby={describedBy("terms")}
              className="mt-1 w-4 h-4 rounded bg-slate-950 border-slate-800 accent-blue-600" />
            <span className="text-xs text-slate-400 font-light">
              I agree to the privacy policy and consent to Nexova Solutions contacting me regarding this message. *
            </span>
          </label>
          {errors.terms && <p id="terms-error" role="alert" className="text-rose-400 text-xs mt-1.5">{errors.terms}</p>}
        </div>

        <button type="submit"
          className="w-full py-4 rounded-xl font-heading font-bold text-white bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 shadow-xl shadow-blue-500/25 transition-all text-sm">
          Send Message
        </button>
      </form>
    </>
  );
}
