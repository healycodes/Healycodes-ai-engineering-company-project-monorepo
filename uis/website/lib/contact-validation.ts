import { isValidEmail } from "@repo/shared-types/domain";

/** The contact form fields. Ported from the old static site's validation.js. */
export interface ContactFormValues {
  fullName: string;
  email: string;
  company: string;
  industry: string;
  service: string;
  notes: string;
  terms: boolean;
}

export type ContactErrors = Partial<Record<keyof ContactFormValues, string>>;

export const emptyContactForm: ContactFormValues = {
  fullName: "",
  email: "",
  company: "",
  industry: "",
  service: "",
  notes: "",
  terms: false,
};

/** Returns one message per invalid field. An empty object means the form is valid. */
export function validateContactForm(values: ContactFormValues): ContactErrors {
  const errors: ContactErrors = {};
  if (values.fullName.trim().length < 2) errors.fullName = "Please enter a valid full name.";
  // Same email rule as the domain model (packages/shared).
  if (!isValidEmail(values.email)) errors.email = "Please enter a valid business email.";
  if (values.company.trim().length < 2) errors.company = "Please enter a valid company name.";
  if (!values.industry) errors.industry = "Please enter a valid industry sector.";
  if (!values.service) errors.service = "Please enter a valid service line.";
  if (!values.terms) errors.terms = "You must accept the terms to proceed.";
  return errors;
}
