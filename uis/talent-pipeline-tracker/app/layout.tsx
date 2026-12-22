import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Talent Pipeline · Nexova Solutions",
  description:
    "Internal tool for Nexova's Talent Selection Operations team to track candidates through each selection process.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      {/* app/(app)/ = tracker views behind the login guard; app/(auth)/ = /login and /register */}
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
