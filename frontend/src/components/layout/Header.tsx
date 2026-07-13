"use client";

import { usePathname } from "next/navigation";
import { User, Bell, HelpCircle } from "lucide-react";

export function Header() {
  const pathname = usePathname();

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
      {/* Date Context */}
      <div className="text-caption text-muted-foreground font-semibold">
        📅 {capitalizedToday}
      </div>

      {/* User Actions context */}
      <div className="flex items-center gap-4">
        {/* Support link */}
        <button
          title="Soporte y Guías"
          className="p-1.5 hover:bg-muted text-muted-foreground hover:text-foreground rounded-lg transition-colors"
        >
          <HelpCircle className="h-4 w-4" />
        </button>

        {/* Notifications */}
        <button
          title="Notificaciones"
          className="p-1.5 hover:bg-muted text-muted-foreground hover:text-foreground rounded-lg transition-colors relative"
        >
          <Bell className="h-4 w-4" />
          <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 bg-primary rounded-full" />
        </button>

        <div className="h-6 w-px bg-border/60" />

        {/* Profile */}
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-full bg-primary/10 border border-primary/20 flex items-center justify-center text-primary">
            <User className="h-3.5 w-3.5" />
          </div>
          <div className="text-left leading-none">
            <p className="text-body-sm text-foreground font-bold">Juan Castro</p>
            <p className="text-caption text-muted-foreground font-semibold">
              Analista Conciliación
            </p>
          </div>
        </div>
      </div>
    </header>
  );
}
