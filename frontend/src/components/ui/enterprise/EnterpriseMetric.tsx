import React from "react";
import { cn } from "@/lib/utils";
import { LucideIcon } from "lucide-react";

interface EnterpriseMetricProps {
  title: string;
  value: string | number;
  description?: string;
  icon?: LucideIcon;
  trend?: {
    value: string;
    type: "up" | "down" | "neutral";
  };
  className?: string;
  onClick?: () => void;
  interactive?: boolean;
}

export function EnterpriseMetric({
  title,
  value,
  description,
  icon: Icon,
  trend,
  className,
  onClick,
  interactive = false
}: EnterpriseMetricProps) {
  return (
    <div
      onClick={onClick}
      className={cn(
        "bg-card border border-border/70 rounded-xl p-5 shadow-xs flex justify-between items-start select-none transition-all duration-200",
        interactive ? "cursor-pointer hover:border-primary/40 active:scale-[0.99] hover:shadow-md hover:-translate-y-0.5" : "hover:shadow-sm",
        className
      )}
    >
      <div className="flex-1 min-w-0 space-y-2 pr-2">
        <p className="text-body-sm text-muted-foreground uppercase truncate">
          {title}
        </p>
        <p
          className="text-foreground leading-none font-black tracking-tight transition-all truncate text-h2 sm:text-h1 md:text-h1 lg:text-h2 xl:text-h1"
          title={value.toString()}
        >
          {value}
        </p>
        {trend && (
          <div className="flex items-center gap-1.5 mt-1">
            <span
              className={cn(
                "text-caption font-bold px-1.5 py-0.5 rounded-full border",
                trend.type === "up" && "bg-emerald-500/10 text-emerald-600 border-emerald-500/20",
                trend.type === "down" && "bg-rose-500/10 text-rose-600 border-rose-500/20",
                trend.type === "neutral" && "bg-muted text-muted-foreground border-border"
              )}
            >
              {trend.value}
            </span>
            {description && (
              <span className="text-caption text-muted-foreground">
                {description}
              </span>
            )}
          </div>
        )}
        {!trend && description && (
          <p className="text-caption text-muted-foreground">
            {description}
          </p>
        )}
      </div>

      {Icon && (
        <div className="w-9 h-9 rounded-lg bg-primary/[0.04] border border-primary/10 flex items-center justify-center text-primary shrink-0">
          <Icon className="h-4 w-4" />
        </div>
      )}
    </div>
  );
}
