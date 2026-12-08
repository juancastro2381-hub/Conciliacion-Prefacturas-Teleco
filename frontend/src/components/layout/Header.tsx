"use client";

import { usePathname } from "next/navigation";
import { ShieldCheck } from "lucide-react";

function getRouteSectionTitle(pathname: string): string {
  if (pathname === "/") return "Centro de Control";
  if (pathname === "/comparisons/new") return "Nueva Comparación";
  if (pathname.startsWith("/comparisons/")) return "Detalle de Conciliación";
  if (pathname === "/comparisons") return "Histórico de Comparaciones";
  if (pathname.startsWith("/annual-tariff-configs")) return "Ajustes Tarifarios Anuales";
  return "Auditoría de Prefacturas";
}

export function Header() {
  const pathname = usePathname();
  const sectionTitle = getRouteSectionTitle(pathname);

  // Fecha de hoy en formato largo y profesional nativo
  const today = new Date();
  const todayStr = today.toLocaleDateString("es-ES", {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
  const capitalizedToday = todayStr.charAt(0).toUpperCase() + todayStr.slice(1);

  return (
    <header className="h-14 border-b border-border/60 bg-card px-6 flex items-center justify-between select-none">
      {/* Section & Date Context */}
      <div className="flex items-center gap-3 min-w-0">
        <span className="text-body-sm font-bold text-foreground truncate">{sectionTitle}</span>
        <span className="hidden sm:inline text-border">•</span>
        <span className="hidden sm:inline text-caption text-muted-foreground font-semibold truncate">
          {capitalizedToday}
        </span>
      </div>

      {/* Operational Workspace Indicator (Sin autenticación simulada) */}
      <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-muted/50 border border-border/60 text-caption font-semibold text-muted-foreground">
        <ShieldCheck className="h-3.5 w-3.5 text-primary shrink-0" />
        <span>Entorno de Auditoría Local</span>
      </div>
    </header>
  );
}
