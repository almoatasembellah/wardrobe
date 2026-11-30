import type { Metadata } from "next";
import { Onest } from "next/font/google";

import "../globals.css";
import "../admin.css";

const latin = Onest({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--font-latin", display: "swap" });

export const metadata: Metadata = {
  title: { default: "Admin", template: "%s · Wardrobe Admin" },
  robots: { index: false, follow: false },
};

// Separate root layout: the dashboard is LTR English and shares nothing with the shop chrome.
export default function AdminRootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" dir="ltr" className={`admin ${latin.variable}`} suppressHydrationWarning>
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
