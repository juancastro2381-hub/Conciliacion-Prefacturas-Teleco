import React from "react";
import { FolderOpen } from "lucide-react";
import { cn } from "@/lib/utils";

interface EnterpriseEmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  icon?: React.ReactNode;
  className?: string;
}

export function EnterpriseEmptyState({
  title,
  description,
  actionLabel,
  onAction,
  icon,
  className
}: EnterpriseEmptyStateProps) {
  return (
    <div
      className={cn(
        "bg-card border border-border/70 rounded-xl p-16 flex flex-col items-center justify-center text-center shadow-xs select-none animate-in fade-in duration-300",
        className
      )}
    >
      <div className="w-14 h-14 bg-primary/[0.04] border border-primary/10 rounded-full flex items-center justify-center text-primary text-xl mb-4">
        {icon || <FolderOpen className="h-6 w-6" />}
      </div>
      <h3 className="text-h3 font-bold text-foreground">{title}</h3>
      <p className="text-body-sm text-muted-foreground mt-1 max-w-[340px] leading-relaxed">
        {description}
      </p>
      {actionLabel && onAction && (
        <button
          onClick={onAction}
          className="mt-5 bg-primary hover:bg-primary/90 text-primary-foreground font-semibold px-4 py-2 rounded-lg text-body-sm shadow-2xs transition-all hover:scale-[1.01] active:scale-[0.99]"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
