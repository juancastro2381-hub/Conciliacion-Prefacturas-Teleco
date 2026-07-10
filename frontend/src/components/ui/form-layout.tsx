import { ReactNode } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface FormSectionProps {
  title: string;
  description?: string;
  children: ReactNode;
  className?: string;
}

export function FormSection({ title, description, children, className }: FormSectionProps) {
  return (
    <div className={cn("space-y-4 border-b border-border/40 pb-6 last:border-0 last:pb-0", className)}>
      <div>
        <h3 className="text-base font-semibold leading-6 text-foreground">{title}</h3>
        {description && (
          <p className="text-sm text-muted-foreground mt-0.5">{description}</p>
        )}
      </div>
      <div className="pt-2">{children}</div>
    </div>
  );
}

interface FormGridProps {
  children: ReactNode;
  columns?: 1 | 2 | 3;
  className?: string;
}

export function FormGrid({ children, columns = 2, className }: FormGridProps) {
  const gridColsClass = 
    columns === 1 
      ? "grid-cols-1" 
      : columns === 3 
      ? "grid-cols-1 md:grid-cols-3" 
      : "grid-cols-1 md:grid-cols-2";

  return (
    <div className={cn("grid gap-6", gridColsClass, className)}>
      {children}
    </div>
  );
}

interface FormCardProps {
  children: ReactNode;
  className?: string;
}

export function FormCard({ children, className }: FormCardProps) {
  return (
    <Card className={cn("border border-border/60 bg-card shadow-xs", className)}>
      <CardContent className="p-6">{children}</CardContent>
    </Card>
  );
}
