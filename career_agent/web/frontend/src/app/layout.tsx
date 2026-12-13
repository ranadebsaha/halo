import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Geist, Geist_Mono } from "next/font/google";

import "./globals.css";

const geistSans = Geist({ subsets: ["latin"], variable: "--font-geist-sans" });
const geistMono = Geist_Mono({ subsets: ["latin"], variable: "--font-geist-mono" });

export const metadata: Metadata = {
  title: "RDS Career Atlas",
  description: "Private goal-first career and opportunity workspace.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // Browser extensions inject attributes (e.g. data-*-installed) on <html>
    // before React hydrates; without this Next reports a false hydration error.
    <html lang="en" suppressHydrationWarning className={`${geistSans.variable} ${geistMono.variable}`}>
      <body className="min-h-screen">
        {children}
      </body>
    </html>
  );
}
