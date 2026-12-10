import React from "react";
import { cn } from "@/lib/utils";

interface EnterpriseCardProps {
  children: React.ReactNode;
  className?: string;
  onClick?: () => void;
  title?: string;
  subtitle?: string;
  headerAction?: React.ReactNode;
}

export function EnterpriseCard({
  children,
  className,
  onClick,
  title,
  subtitle,
  headerAction
}: EnterpriseCardProps) {
  const isClickable = !!onClick;

  return (
    <div
      onClick={onClick}
      className={cn(
        "bg-card border border-border/70 rounded-xl p-4 sm:p-6 shadow-2xs transition-all duration-200",
        isClickable && "hover:shadow-xs hover:border-border-hover cursor-pointer hover:scale-[1.002] active:scale-[0.998]",
        className
      )}
    >
      {(title || subtitle || headerAction) && (
        <div className="flex flex-wrap justify-between items-start gap-2 pb-4 mb-4 border-b border-border/40">
          <div className="space-y-0.5 min-w-0">
            {title && <h3 className="text-h2 font-bold text-foreground">{title}</h3>}
            {subtitle && <p className="text-body-sm text-muted-foreground">{subtitle}</p>}
          </div>
          {headerAction && <div className="shrink-0">{headerAction}</div>}
        </div>
      )}
      <div className="text-body">{children}</div>
    </div>
  );
}
