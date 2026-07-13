import React from "react";
import { cn } from "@/lib/utils";

interface EnterpriseBadgeProps {
  status: "PASS" | "FAIL" | "BORRADOR" | "PROCESANDO" | "COMPLETADO" | "ERROR" | string;
  className?: string;
  children?: React.ReactNode;
}

export function EnterpriseBadge({ status, className, children }: EnterpriseBadgeProps) {
  const norm = status.toUpperCase();

  let styles = "bg-muted text-muted-foreground border-muted-foreground/20";
  let label = children || status;

  if (norm === "PASS" || norm === "COMPLETADO") {
    styles = "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
    label = children || "PASS";
  } else if (norm === "FAIL" || norm === "ERROR") {
    styles = "bg-rose-500/10 text-rose-600 border-rose-500/20";
    label = children || "FAIL";
  } else if (norm === "PROCESANDO") {
    styles = "bg-blue-500/10 text-blue-600 border-blue-500/20 animate-pulse";
    label = children || "Procesando";
  } else if (norm === "BORRADOR") {
    styles = "bg-amber-500/10 text-amber-600 border-amber-500/20";
    label = children || "Borrador";
  }

  return (
    <span
      className={cn(
        "inline-flex items-center px-2 py-0.5 rounded-full text-badge border",
        styles,
        className
      )}
    >
      {label}
    </span>
  );
}
