import React from "react";
import { AlertTriangle, Info, CheckCircle2, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

interface EnterpriseAlertProps {
  type?: "info" | "warning" | "error" | "success";
  title?: string;
  description: string;
  className?: string;
}

export function EnterpriseAlert({ type = "info", title, description, className }: EnterpriseAlertProps) {
  let icon = <Info className="h-4 w-4 text-blue-500 mt-0.5" />;
  let styles = "bg-blue-500/[0.03] border-blue-500/20 text-blue-700";

  if (type === "warning") {
    icon = <AlertTriangle className="h-4 w-4 text-amber-500 mt-0.5" />;
    styles = "bg-amber-500/[0.03] border-amber-500/20 text-amber-700";
  } else if (type === "error") {
    icon = <AlertCircle className="h-4 w-4 text-rose-500 mt-0.5" />;
    styles = "bg-rose-500/[0.03] border-rose-500/20 text-rose-700";
  } else if (type === "success") {
    icon = <CheckCircle2 className="h-4 w-4 text-emerald-500 mt-0.5" />;
    styles = "bg-emerald-500/[0.03] border-emerald-500/20 text-emerald-700";
  }

  return (
    <div
      className={cn(
        "border rounded-xl p-4 flex gap-3 text-body-sm leading-relaxed shadow-2xs animate-in fade-in duration-300",
        styles,
        className
      )}
    >
      <div className="shrink-0">{icon}</div>
      <div className="space-y-0.5">
        {title && <p className="text-h4 text-foreground font-bold">{title}</p>}
        <p className="text-muted-foreground">{description}</p>
      </div>
    </div>
  );
}
