import { FileQuestion } from "lucide-react";
import { Button } from "@/components/ui/button";

interface DataTableEmptyStateProps {
  title: string;
  description: string;
  icon?: React.ReactNode;
  actionLabel?: string;
  onAction?: () => void;
}

export function DataTableEmptyState({
  title,
  description,
  icon,
  actionLabel,
  onAction,
}: DataTableEmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 min-h-[350px] border border-dashed border-border rounded-lg bg-card text-center select-none animate-in fade-in-50 slide-in-from-bottom-2 duration-300">
      {/* Icon */}
      <div className="mx-auto w-12 h-12 rounded-full bg-muted/65 flex items-center justify-center mb-4 text-muted-foreground/80">
        {icon ?? <FileQuestion className="h-6 w-6" />}
      </div>

      {/* Text Info */}
      <h3 className="text-lg font-semibold text-foreground tracking-tight mb-1">
        {title}
      </h3>
      <p className="text-sm text-muted-foreground max-w-sm mx-auto mb-5 leading-relaxed">
        {description}
      </p>

      {/* Optional CTA */}
      {actionLabel && onAction && (
        <Button
          onClick={onAction}
          className="shadow-sm focus-visible:ring-1 focus-visible:ring-ring hover:scale-[1.01] transition-transform"
        >
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
