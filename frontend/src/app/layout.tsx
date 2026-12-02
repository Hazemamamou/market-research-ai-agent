import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Market Research AI",
  description: "Evidence-driven AI market research dashboard",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}