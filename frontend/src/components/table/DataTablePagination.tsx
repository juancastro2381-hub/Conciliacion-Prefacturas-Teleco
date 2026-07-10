import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { CONFIG } from "@/lib/config";
import { DataTablePaginationProps } from "@/types/datatable";

export function DataTablePagination({
  pageIndex,
  pageSize,
  pageCount,
  totalItems,
  onPageChange,
  onPageSizeChange,
}: DataTablePaginationProps) {
  const startItem = (pageIndex - 1) * pageSize + 1;
  const endItem = Math.min(pageIndex * pageSize, totalItems);

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-4 px-2 py-3 border-t border-border/60 text-sm text-muted-foreground select-none">
      {/* Total Items Info */}
      <div>
        {totalItems > 0 ? (
          <p>
            Mostrando <span className="font-semibold text-foreground">{startItem}</span> a{" "}
            <span className="font-semibold text-foreground">{endItem}</span> de{" "}
            <span className="font-semibold text-foreground">{totalItems}</span> registros
          </p>
        ) : (
          <p>Sin registros</p>
        )}
      </div>

      {/* Pagination Controls */}
      <div className="flex flex-wrap items-center gap-6 sm:gap-8">
        {/* Page Size Selector */}
        <div className="flex items-center space-x-2">
          <p className="whitespace-nowrap font-medium">Registros por página</p>
          <Select
            value={String(pageSize)}
            onValueChange={(val) => {
              onPageSizeChange(Number(val));
              onPageChange(1); // Reset a página 1 al cambiar de tamaño
            }}
          >
            <SelectTrigger className="h-8 w-[70px] focus:ring-1 focus:ring-ring">
              <SelectValue placeholder={pageSize} />
            </SelectTrigger>
            <SelectContent side="top">
              {CONFIG.pagination.pageSizeOptions.map((option) => (
                <SelectItem key={option} value={String(option)}>
                  {option}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Current Page Indicator */}
        <div className="flex items-center justify-center font-medium">
          Página {pageIndex} de {Math.max(pageCount, 1)}
        </div>

        {/* Navigation Buttons */}
        <div className="flex items-center space-x-1.5">
          <Button
            variant="outline"
            className="hidden h-8 w-8 p-0 lg:flex focus-visible:ring-1 focus-visible:ring-ring"
            onClick={() => onPageChange(1)}
            disabled={pageIndex <= 1}
            aria-label="Primera página"
          >
            <span className="sr-only">Ir a la primera página</span>
            <ChevronsLeft className="h-4 w-4" />
          </Button>
          <Button
            variant="outline"
            className="h-8 w-8 p-0 focus-visible:ring-1 focus-visible:ring-ring"
            onClick={() => onPageChange(pageIndex - 1)}
            disabled={pageIndex <= 1}
            aria-label="Página anterior"
          >
            <span className="sr-only">Ir a la página anterior</span>
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <Button
            variant="outline"
            className="h-8 w-8 p-0 focus-visible:ring-1 focus-visible:ring-ring"
            onClick={() => onPageChange(pageIndex + 1)}
            disabled={pageIndex >= pageCount}
            aria-label="Página siguiente"
          >
            <span className="sr-only">Ir a la página siguiente</span>
            <ChevronRight className="h-4 w-4" />
          </Button>
          <Button
            variant="outline"
            className="hidden h-8 w-8 p-0 lg:flex focus-visible:ring-1 focus-visible:ring-ring"
            onClick={() => onPageChange(pageCount)}
            disabled={pageIndex >= pageCount}
            aria-label="Última página"
          >
            <span className="sr-only">Ir a la última página</span>
            <ChevronsRight className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
