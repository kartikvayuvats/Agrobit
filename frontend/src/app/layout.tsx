import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agrobit | Precision Agriculture & Sentinel-2 GIS Platform",
  description:
    "Live Sentinel-2 NDVI/NDWI analysis, four management zones, 12m AB tractor tramlines, and machine-ready prescription exports.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased selection:bg-emerald-500/30 selection:text-emerald-100">
        {children}
      </body>
    </html>
  );
}

