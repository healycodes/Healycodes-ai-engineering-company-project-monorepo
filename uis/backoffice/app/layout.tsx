import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { TelemetryListeners } from "@/components/telemetry/TelemetryListeners";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono-face" });

export const metadata: Metadata = {
  title: { default: "Nexova Backoffice", template: "%s | Nexova Backoffice" },
  description: "Internal tools for Nexova Solutions staff.",
  robots: { index: false, follow: false },
};

/**
 * Root layout: fonts and <body> only.
 * - app/(app)/   internal views, behind the login guard, with the sidebar
 * - app/(auth)/  /login and /register, public
 * The public website lives in uis/website and has no login.
 */
export default function BackofficeLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`}>
      <body className="font-sans antialiased">
        <TelemetryListeners />
        {children}
      </body>
    </html>
  );
}
