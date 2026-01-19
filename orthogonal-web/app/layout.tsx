import type { Metadata } from "next";
import { inter, jetbrainsMono } from "@/lib/fonts";
import { LanguageProvider } from "@/context/LanguageContext";
import "./globals.css";

export const metadata: Metadata = {
  title: "ORTHOGONAL | Autonomous Operational Integrity",
  description: "Deploy non-human agents for finance & retail operations. Eliminate human error from critical processes.",
  keywords: ["automation", "AI", "logistics", "supply chain", "PROCTOR", "ARBITER", "price integrity", "cognitive engineering"],
  authors: [{ name: "ORTHOGONAL Systems" }],
  openGraph: {
    title: "ORTHOGONAL | Autonomous Operational Integrity",
    description: "Deploy non-human agents for finance & retail operations",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="antialiased bg-orthogonal-black text-orthogonal-white min-h-screen">
        <LanguageProvider>
          {children}
        </LanguageProvider>
      </body>
    </html>
  );
}
