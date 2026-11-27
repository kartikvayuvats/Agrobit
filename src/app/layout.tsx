import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agrobit | Geospatial Agricultural Intelligence",
  description:
    "Precision agricultural intelligence platform for field boundary analysis, NDVI health, and equipment tramline guidance.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#0b0f0d] font-sans text-zinc-100 antialiased">
        {children}
      </body>
    </html>
  );
}
