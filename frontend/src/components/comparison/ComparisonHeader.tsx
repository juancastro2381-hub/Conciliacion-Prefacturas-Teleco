import Link from "next/link";
import { Plus } from "lucide-react";
import { ROUTES } from "@/lib/constants/routes";
import { Button } from "@/components/ui/button";

interface ComparisonHeaderProps {
  title: string;
  subtitle: string;
}

export function ComparisonHeader({ title, subtitle }: ComparisonHeaderProps) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border/40 pb-5 select-none">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          {title}
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          {subtitle}
        </p>
      </div>
      <div>
        <Button
          render={
            <Link href={ROUTES.COMPARISONS.NEW} className="flex items-center gap-2" />
          }
          className="w-full sm:w-auto shadow-sm focus-visible:ring-1 focus-visible:ring-ring hover:scale-[1.01] transition-transform"
        >
          <Plus className="h-4 w-4" />
          Nueva Comparación
        </Button>
      </div>
    </div>
  );
}
