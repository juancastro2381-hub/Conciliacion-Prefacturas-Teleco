import React from "react";
import { cn } from "@/lib/utils";

interface EnterpriseToolbarProps {
  children: React.ReactNode;
  className?: string;
}

export function EnterpriseToolbar({ children, className }: EnterpriseToolbarProps) {
  return (
    <div
      className={cn(
        "bg-card border border-border/70 p-4 rounded-xl shadow-2xs flex flex-wrap gap-4 items-center justify-between text-body animate-in fade-in duration-200 select-none",
        className
      )}
    >
      {children}
    </div>
  );
}
