import { company } from "@/content/site";
import { Icon, type IconName } from "@/components/ui/Icon";

// Social profile URLs are not in the briefing yet, so the links point nowhere for now.
const socials: Array<{ label: string; icon: IconName }> = [
  { label: "LinkedIn", icon: "linkedin" },
  { label: "X (Twitter)", icon: "xTwitter" },
  { label: "GitHub", icon: "github" },
];

export function SiteFooter() {
  return (
    <footer className="bg-slate-950 border-t border-slate-800/80 py-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row justify-between items-center gap-6">
        <p className="text-slate-500 text-xs">
          &copy; {new Date().getFullYear()} {company.legalName} All rights reserved. | {company.hubs.join(" • ")}
        </p>
        <div className="flex space-x-6 text-slate-400">
          {socials.map((social) => (
            <a key={social.label} href="#" className="hover:text-blue-400 transition-colors" aria-label={social.label}>
              <Icon name={social.icon} className="h-5 w-5" />
            </a>
          ))}
        </div>
      </div>
    </footer>
  );
}
