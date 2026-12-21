import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { Sidebar } from "@/components/layout/Sidebar";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono-face" });

export const metadata: Metadata = {
  title: { default: "Nexova Backoffice", template: "%s | Nexova Backoffice" },
  description: "Internal tools for Nexova Solutions staff.",
  robots: { index: false, follow: false },
};

/** Internal app layout: fixed sidebar + content area. Separate from the public site in uis/website. */
export default function BackofficeLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`}>
      <body className="font-sans antialiased">
        <div className="min-h-screen lg:pl-64">
          <Sidebar />
          <main className="px-4 py-8 sm:px-8 lg:px-10 max-w-7xl">{children}</main>
        </div>
      </body>
    </html>
  );
}
