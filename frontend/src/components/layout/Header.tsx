"use client";

import { usePathname } from "next/navigation";
import { Menu, ShieldCheck } from "lucide-react";

function getRouteSectionTitle(pathname: string): string {
  if (pathname === "/") return "Centro de Control";
  if (pathname === "/comparisons/new") return "Nueva Comparación";
  if (pathname.startsWith("/comparisons/")) return "Detalle de Conciliación";
  if (pathname === "/comparisons") return "Histórico de Comparaciones";
  if (pathname.startsWith("/annual-tariff-configs")) return "Ajustes Tarifarios Anuales";
  return "Auditoría de Prefacturas";
}

interface HeaderProps {
  onOpenMobileNav?: () => void;
}

export function Header({ onOpenMobileNav }: HeaderProps = {}) {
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
    <header className="h-14 border-b border-border/60 bg-card px-4 sm:px-6 flex items-center justify-between gap-2 select-none">
      {/* Section & Date Context */}
      <div className="flex items-center gap-2 sm:gap-3 min-w-0">
        {onOpenMobileNav && (
          <button
            type="button"
            onClick={onOpenMobileNav}
            aria-label="Abrir menú de navegación"
            className="lg:hidden inline-flex items-center justify-center p-1.5 -ml-1 rounded-md text-foreground hover:bg-muted transition-colors cursor-pointer shrink-0"
          >
            <Menu className="h-5 w-5" />
          </button>
        )}
        <span className="text-body-sm font-bold text-foreground truncate">{sectionTitle}</span>
        <span className="hidden sm:inline text-border">•</span>
        <span className="hidden sm:inline text-caption text-muted-foreground font-semibold truncate">
          {capitalizedToday}
        </span>
      </div>

      {/* Operational Workspace Indicator (Sin autenticación simulada) */}
      <div className="flex items-center gap-1.5 sm:gap-2 px-2.5 sm:px-3 py-1 rounded-full bg-muted/50 border border-border/60 text-caption font-semibold text-muted-foreground shrink-0">
        <ShieldCheck className="h-3.5 w-3.5 text-primary shrink-0" />
        <span className="hidden sm:inline">Entorno de Auditoría Local</span>
        <span className="sm:hidden">Local</span>
      </div>
    </header>
  );
}
