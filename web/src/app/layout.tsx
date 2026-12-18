import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { ShawnLogo } from "@/components/ShawnLogo";

export const metadata: Metadata = {
  title: "$hawn — Intelligent AI Payments Platform",
  description:
    "Self-hosted voice-first AI payments platform connecting schools, municipalities, utilities, businesses, and banks.",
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
            <nav className="flex items-center gap-2 sm:gap-4 text-sm font-medium">
              <Link
                href="/"
                className="rounded-lg px-3 py-1.5 text-slate-200 hover:bg-emerald-900/40 hover:text-emerald-300 transition"
              >
                Citizen App
              </Link>
              <Link
                href="/portals"
                className="rounded-lg px-3 py-1.5 text-slate-200 hover:bg-emerald-900/40 hover:text-emerald-300 transition"
              >
                Institution Portals
              </Link>
              <Link
                href="/admin"
                className="rounded-lg px-3 py-1.5 text-amber-300 hover:bg-amber-900/30 transition"
              >
                HQ Admin
              </Link>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>
      </body>
    </html>
  );
}
