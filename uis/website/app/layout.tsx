import type { Metadata } from "next";
import { Inter, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const jakarta = Plus_Jakarta_Sans({ subsets: ["latin"], variable: "--font-jakarta", weight: ["500", "600", "700", "800"] });

export const metadata: Metadata = {
  metadataBase: new URL("https://nexovasolutions.com"),
  title: {
    default: "Nexova Solutions | Talent Acquisition & HR Consulting",
    template: "%s | Nexova Solutions",
  },
  description:
    "Nexova Solutions connects mid-sized tech, retail, and finance companies with top-tier talent, outsourced support teams, and executive training.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${jakarta.variable}`}>
      <body className="bg-slate-950 text-slate-100 font-sans antialiased">{children}</body>
    </html>
  );
}
