import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Monitor NDVI de Lotes",
  description:
    "Mirá cómo vino cada campaña de tu lote, vista desde el satélite: el verde del lote, campaña por campaña, y el patrón de doble cultivo cuando aparece.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
