import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DataTableToolbarProps } from "@/types/datatable";

export function DataTableToolbar({
  children,
  actions,
  showReset,
  onReset,
}: DataTableToolbarProps) {
  return (
    <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4 py-4 select-none">
      {/* Filters (Left side) */}
      <div className="flex flex-1 flex-col sm:flex-row items-stretch sm:items-center gap-2">
        {children}
        {showReset && onReset && (
          <Button
            variant="ghost"
            onClick={onReset}
            className="h-8 px-2 lg:px-3 text-xs font-semibold gap-1 text-muted-foreground hover:text-foreground"
          >
            Resetear filtros
            <X className="h-3 w-3" />
          </Button>
        )}
      </div>

      {/* Actions (Right side, like "New Comparison" button) */}
      <div className="flex items-center gap-2">
        {actions}
      </div>
    </div>
  );
}
