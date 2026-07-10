"use client";

/**
 * Sidebar — Navegación principal del sistema.
 * Links a las 3 secciones principales de la aplicación.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

interface NavItem {
  id: string;
  href: string;
  label: string;
  icon: string;
  description: string;
}

const NAV_ITEMS: NavItem[] = [
  {
    id: "nav-historico",
    href: "/comparisons",
    label: "Histórico Comparaciones",
    icon: "📋",
    description: "Ver todas las comparaciones",
  },
  {
    id: "nav-nueva",
    href: "/comparisons/new",
    label: "Nueva Comparación",
    icon: "➕",
    description: "Crear nueva comparación",
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-64 min-h-screen bg-sidebar border-r border-sidebar-border flex flex-col">
      {/* Logo / Brand */}
      <div className="px-6 py-5 border-b border-sidebar-border">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center text-primary-foreground font-bold text-sm">
            T
          </div>
          <div>
            <p className="text-sm font-semibold text-sidebar-foreground leading-none">
              Prefacturas
            </p>
            <p className="text-xs text-sidebar-foreground/60 mt-0.5">Teleco</p>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4">
        <p className="px-3 mb-2 text-xs font-medium text-sidebar-foreground/50 uppercase tracking-wider">
          Comparaciones
        </p>
        <ul className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive =
              item.href === "/comparisons"
                ? pathname === "/comparisons"
                : pathname.startsWith(item.href);

            return (
              <li key={item.id}>
                <Link
                  id={item.id}
                  href={item.href}
                  className={cn(
                    "flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors",
                    isActive
                      ? "bg-sidebar-accent text-sidebar-accent-foreground font-medium"
                      : "text-sidebar-foreground/70 hover:bg-sidebar-accent/50 hover:text-sidebar-foreground"
                  )}
                >
                  <span className="text-base">{item.icon}</span>
                  <div>
                    <p className="leading-none">{item.label}</p>
                    <p className="text-xs text-current/60 mt-0.5">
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
        <p className="text-xs text-sidebar-foreground/40">Fase 1 v2</p>
      </div>
    </aside>
  );
}
