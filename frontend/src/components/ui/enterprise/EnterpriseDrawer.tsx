"use client";

import React, { useEffect } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

interface EnterpriseDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}

export function EnterpriseDrawer({
  isOpen,
  onClose,
  title,
  subtitle,
  children
}: EnterpriseDrawerProps) {
  // Manejar tecla ESC para cerrar el drawer
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  // Bloquear el scroll del body cuando el drawer esté abierto
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = "hidden";
    } else {
      document.body.style.overflow = "";
    }
    return () => {
      document.body.style.overflow = "";
    };
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 select-none animate-in fade-in duration-200">
      {/* Backdrop */}
      <div
        onClick={onClose}
        className="fixed inset-0 bg-background/30 backdrop-blur-xs transition-opacity"
        aria-hidden="true"
      />

      {/* Drawer Container */}
      <div
        className={cn(
          "fixed right-0 top-0 h-full bg-card border-l border-border/80 shadow-2xl flex flex-col z-50 transition-transform duration-300 ease-in-out",
          "w-full sm:w-[500px] animate-in slide-in-from-right duration-300"
        )}
        role="dialog"
        aria-modal="true"
      >
        {/* Header */}
        <div className="flex items-start justify-between border-b border-border/40 p-5 shrink-0 bg-muted/10">
          <div className="space-y-1">
            <h2 className="text-h3 font-black tracking-tight text-foreground leading-tight">
              {title}
            </h2>
            {subtitle && (
              <p className="text-body-sm text-muted-foreground font-medium">
                {subtitle}
              </p>
            )}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 hover:bg-muted text-muted-foreground hover:text-foreground transition-colors focus-visible:ring-2 focus-visible:ring-ring shrink-0"
            aria-label="Cerrar panel"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 text-body">
          {children}
        </div>
      </div>
    </div>
  );
}
