"use client";

/**
 * Sidebar — Navegación principal del sistema.
 * Links a las secciones principales de la aplicación con iconos de Lucide.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { 
  LayoutDashboard, 
  History, 
  PlusCircle, 
  Sliders,
  X
} from "lucide-react";
import React from "react";

interface NavItem {
  id: string;
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  description: string;
}

const NAV_ITEMS: NavItem[] = [
  {
    id: "nav-dashboard",
    href: "/",
    label: "Centro de Control",
    icon: LayoutDashboard,
    description: "Panel e indicadores globales",
  },
  {
    id: "nav-historico",
    href: "/comparisons",
    label: "Histórico Comparaciones",
    icon: History,
    description: "Ver todas las comparaciones",
  },
  {
    id: "nav-nueva",
    href: "/comparisons/new",
    label: "Nueva Comparación",
    icon: PlusCircle,
    description: "Crear nueva comparación",
  },
  {
    id: "nav-ajustes-vigencia",
    href: "/annual-tariff-configs",
    label: "Ajuste Tarifario Anual",
    icon: Sliders,
    description: "Tarifas de vigencia anual",
  },
];

interface SidebarProps {
  onNavigate?: () => void;
  onClose?: () => void;
  className?: string;
}

export function Sidebar({ onNavigate, onClose, className }: SidebarProps = {}) {
  const pathname = usePathname();

  return (
    <aside
      className={cn(
        "w-64 shrink-0 min-h-screen bg-sidebar border-r border-sidebar-border flex flex-col select-none",
        className
      )}
    >
      {/* Logo / Brand */}
      <div className="px-6 py-5 border-b border-sidebar-border flex items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center text-primary-foreground font-black text-sm shadow-xs">
            T
          </div>
          <div>
            <p className="text-body-sm font-bold text-sidebar-foreground tracking-tight leading-none">
              Prefacturas
            </p>
            <p className="text-caption text-sidebar-foreground/60 font-semibold mt-0.5">Teleco Audit</p>
          </div>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar menú de navegación"
            className="lg:hidden p-1.5 rounded-md text-sidebar-foreground/70 hover:bg-sidebar-accent/50 hover:text-sidebar-foreground transition-colors cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4">
        <p className="px-3 mb-2 text-caption font-bold text-sidebar-foreground/50 uppercase tracking-wider">
          Módulos del Sistema
        </p>
        <ul className="space-y-1">
          {NAV_ITEMS.map((item) => {
            // Regla de activación estricta de rutas
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            const Icon = item.icon;

            return (
              <li key={item.id}>
                <Link
                  id={item.id}
                  href={item.href}
                  onClick={onNavigate}
                  className={cn(
                    "flex items-center gap-3 px-3 py-2.5 rounded-lg text-body transition-all",
                    isActive
                      ? "bg-primary/[0.04] border border-primary/10 text-primary font-bold shadow-2xs"
                      : "text-sidebar-foreground/70 hover:bg-sidebar-accent/50 hover:text-sidebar-foreground border border-transparent"
                  )}
                >
                  <Icon className={cn("h-4 w-4 shrink-0", isActive ? "text-primary" : "text-muted-foreground")} />
                  <div>
                    <p className="leading-none text-body font-bold">{item.label}</p>
                    <p className="text-caption text-muted-foreground mt-0.5 leading-none">
                      {item.description}
                    </p>
                  </div>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      {/* Footer */}
      <div className="px-6 py-4 border-t border-sidebar-border">
        <p className="text-caption text-sidebar-foreground/40 font-semibold">Enterprise v1.2</p>
      </div>
    </aside>
  );
}
