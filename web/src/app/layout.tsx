import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { ShawnLogo } from "@/components/ShawnLogo";

export const metadata: Metadata = {
  title: "$hawn — Smart Payments Platform",
  description:
    "Self-hosted voice-first smart payments platform connecting schools, municipalities, utilities, businesses, and banks.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased bg-[#061311] text-slate-100">
        <header className="sticky top-0 z-40 border-b border-emerald-900/60 bg-[#061311]/90 backdrop-blur">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
            <Link href="/" className="hover:opacity-95 transition">
              <ShawnLogo size="md" showSubtitle />
            </Link>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>
      </body>
    </html>
  );
}
