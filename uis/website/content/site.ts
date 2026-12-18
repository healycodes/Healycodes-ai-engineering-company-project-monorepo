/**
 * Website copy in one place. Company facts come from BRIEFING.md and
 * memory-bank/productContext.md. Anything not from those sources is marked.
 */

export const company = {
  name: "Nexova Solutions",
  legalName: "Nexova Solutions S.L.",
  founded: 2011,
  founder: "Laura Mendoza",
  employees: 120,
  revenue: "$8M",
  hubs: ["Valencia", "Miami"],
  url: "https://nexovasolutions.com",
};

export const yearsInBusiness = new Date().getFullYear() - company.founded;

export type ServiceId = "talent" | "support" | "training";
export type Accent = "blue" | "indigo" | "sky";

export interface Service {
  id: ServiceId;
  icon: "userCheck" | "headset" | "presentation";
  accent: Accent;
  name: string;
  summary: string;
  detail: {
    title: string;
    badge: string;
    description: string;
    highlights: string[];
  };
}

export const services: Service[] = [
  {
    id: "talent",
    icon: "userCheck",
    accent: "blue",
    name: "Talent Selection",
    summary: "40 expert recruitment consultants running end-to-end headhunting for executive and mid-management roles.",
    detail: {
      title: "Talent Selection Operations",
      badge: "Headhunting & Recruitment",
      description:
        "Our team of 40 selection consultants connects technology, retail and financial services companies with executive leadership and core technical professionals, from the first briefing to the final placement.",
      // Hiring SLA from productContext.md (averages, not guarantees).
      highlights: [
        "Average time to shortlist: 5 weeks (specialised technical), 6 weeks (managerial), 8 weeks (executive)",
        "Shortlists of 3 to 4 screened candidates",
        "One extra search round at no cost if the whole shortlist is rejected with specific feedback",
      ],
    },
  },
  {
    id: "support",
    icon: "headset",
    accent: "indigo",
    name: "Support Outsourcing",
    summary: "30 dedicated agents handling phone, email, and chat incidents for tech, retail, and finance partners.",
    detail: {
      title: "Customer Support Outsourcing",
      badge: "Operations & Helpdesk",
      description:
        "A dedicated team of 30 support agents handling customer incidents by phone, email and chat on behalf of technology, retail and finance clients.",
      highlights: [
        "Committed 24-hour resolution SLA",
        "Phone, email and chat channels",
        "Teams from 5 agents, with a 6-month minimum term",
      ],
    },
  },
  {
    id: "training",
    icon: "presentation",
    accent: "sky",
    name: "Corporate Training",
    summary: "Tailored workshops and webinars covering soft skills, communication, and executive leadership development.",
    detail: {
      title: "Corporate Leadership Training",
      badge: "Executive Development",
      description:
        "Courses, workshops and webinars on leadership, communication and team management, designed and delivered by a team of 12 led by Elena Vargas.",
      highlights: [
        "4, 8 and 12-week programmes",
        "Groups of up to 15 people (custom quote for larger groups)",
        "Remote and on-site delivery",
      ],
    },
  },
];

export interface Testimonial {
  quote: string;
  name: string;
  role: string;
  photo: string;
}

/**
 * PLACEHOLDER: these testimonials are not in BRIEFING.md. Marketing must replace
 * them with approved quotes before the site goes live (see memory-bank/progress.md).
 */
export const testimonials: Testimonial[] = [
  {
    quote:
      "Nexova’s talent selection team placed three principal engineers ahead of schedule. Their screening process saved us over 80 hours of internal interviews.",
    name: "Elena Rostova",
    role: "VP of Engineering, FinTech Global",
    photo: "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=150&q=80",
  },
  {
    quote:
      "Outsourcing our tier-1 support to Roberto's team at Nexova helped us meet our 24-hour SLA targets consistently. Outstanding professionalism!",
    name: "Marcus Vance",
    role: "Head of Customer Operations, RetailFlow",
    photo: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=150&q=80",
  },
  {
    quote:
      "The executive leadership workshops delivered by Elena Vargas completely revitalized our manager communication and reduced team turnover.",
    name: "Sarah Lin",
    role: "Chief People Officer, CloudScale",
    photo: "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?auto=format&fit=crop&w=150&q=80",
  },
];

export interface Insight {
  category: string;
  accent: Accent;
  title: string;
  excerpt: string;
  date: string;
  readTime: string;
  image: string;
  imageAlt: string;
}

export const insights: Insight[] = [
  {
    category: "Headhunting & HR",
    accent: "blue",
    title: "How AI Screening Accelerates Executive Search without Losing Human Touch",
    excerpt: "Discover how intelligent candidate parsing helps consultants discover top 1% talent faster.",
    date: "July 18, 2026",
    readTime: "5 min read",
    image: "https://images.unsplash.com/photo-1522071820081-009f0129c71c?auto=format&fit=crop&w=600&q=80",
    imageAlt: "Team reviewing candidates around a table",
  },
  {
    category: "Customer Support",
    accent: "indigo",
    title: "Meeting Strict SLA Targets: Building High-Performance Support Teams",
    excerpt: "Key frameworks for maintaining sub-24h resolution times across tech and retail channels.",
    date: "July 10, 2026",
    readTime: "4 min read",
    image: "https://images.unsplash.com/photo-1531482615713-2afd69097998?auto=format&fit=crop&w=600&q=80",
    imageAlt: "Support team working at laptops",
  },
  {
    category: "Leadership",
    accent: "sky",
    title: "Why Soft Skills Are the Missing Link in Tech Management Leadership",
    excerpt: "Empowering senior software engineers and team leads with communication tools that work.",
    date: "June 29, 2026",
    readTime: "6 min read",
    image: "https://images.unsplash.com/photo-1517245386807-bb43f82c33c4?auto=format&fit=crop&w=600&q=80",
    imageAlt: "Trainer leading a workshop",
  },
];

export const stats: Array<{ value: string; label: string; accent: Accent }> = [
  { value: String(company.employees), label: "Team Members", accent: "blue" },
  { value: company.revenue, label: "Annual Revenue", accent: "indigo" },
  { value: `${yearsInBusiness}+`, label: "Years Experience", accent: "sky" },
  { value: String(company.hubs.length), label: "Hubs (Spain & USA)", accent: "blue" },
];

export const navLinks = [
  { href: "/#services", label: "Business Lines" },
  { href: "/#testimonials", label: "Testimonials" },
  { href: "/#blog", label: "Insights" },
  { href: "/#about", label: "About" },
];

export const contactOptions = {
  industries: [
    { value: "tech", label: "Technology / SaaS" },
    { value: "retail", label: "Retail & E-Commerce" },
    { value: "finance", label: "Financial Services" },
    { value: "other", label: "Other" },
  ],
  services: [
    { value: "talent", label: "Talent Selection (Headhunting)" },
    { value: "support", label: "Customer Support Outsourcing" },
    { value: "training", label: "Corporate Leadership Training" },
    { value: "general", label: "General Contact / Inquiry" },
  ],
};

/** Copy for the error boundary (app/error.tsx) and the 404 page (app/not-found.tsx). */
export const errorPages = {
  error: {
    title: "Something went wrong",
    body: "This page couldn’t load properly. Please try again, or go back to the home page. If the problem continues, reach our team through the contact form.",
    retryLabel: "Try again",
    homeLabel: "Back to home",
    contactLabel: "Contact us",
  },
  notFound: {
    title: "Page not found",
    body: "The page you’re looking for doesn’t exist or has moved.",
    homeLabel: "Back to home",
  },
};
