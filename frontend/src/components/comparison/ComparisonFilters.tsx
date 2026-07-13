"use client";

import { Search, X } from "lucide-react";
import { PROVIDERS } from "@/lib/constants/providers";
import { STATUS_STYLING } from "@/lib/constants/status";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { EnterpriseToolbar } from "@/components/ui/enterprise/EnterpriseToolbar";

interface ComparisonFiltersProps {
  searchInput: string;
  onSearchChange: (value: string) => void;
  currentProvider: string;
  onProviderChange: (value: string | null) => void;
  currentStatus: string;
  onStatusChange: (value: string | null) => void;
  isFiltered: boolean;
  onReset: () => void;
}

export function ComparisonFilters({
  searchInput,
  onSearchChange,
  currentProvider,
  onProviderChange,
  currentStatus,
  onStatusChange,
  isFiltered,
  onReset,
}: ComparisonFiltersProps) {
  return (
    <EnterpriseToolbar className="mb-4">
      {/* Search Input */}
      <div className="relative flex-1 min-w-[240px]">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Buscar por nombre..."
          value={searchInput}
          onChange={(e) => onSearchChange(e.target.value)}
          className="pl-9 pr-8 h-9 focus-visible:ring-1 focus-visible:ring-ring bg-background border-border/80"
          aria-label="Buscar comparaciones por nombre"
        />
        {searchInput && (
          <Button
            variant="ghost"
            onClick={() => onSearchChange("")}
            className="absolute right-0 top-0 h-9 w-9 p-0 hover:bg-transparent text-muted-foreground hover:text-foreground"
            aria-label="Limpiar búsqueda"
          >
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>

      {/* Filters Group */}
      <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
        {/* Provider Select Filter */}
        <div className="w-full md:w-[180px]">
          <Select value={currentProvider} onValueChange={onProviderChange}>
            <SelectTrigger className="h-9 focus:ring-1 focus:ring-ring bg-background border-border/80 text-xs">
              <SelectValue placeholder="Proveedor" />
            </SelectTrigger>
            <SelectContent className="text-xs">
              <SelectItem value="all">Todos los proveedores</SelectItem>
              {PROVIDERS.map((prov) => (
                <SelectItem key={prov.value} value={prov.value}>
                  {prov.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Status Select Filter */}
        <div className="w-full md:w-[180px]">
          <Select value={currentStatus} onValueChange={onStatusChange}>
            <SelectTrigger className="h-9 focus:ring-1 focus:ring-ring bg-background border-border/80 text-xs">
              <SelectValue placeholder="Estado" />
            </SelectTrigger>
            <SelectContent className="text-xs">
              <SelectItem value="all">Todos los estados</SelectItem>
              {Object.entries(STATUS_STYLING).map(([key, style]) => (
                <SelectItem key={key} value={key}>
                  {style.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Reset Filters button */}
        {isFiltered && (
          <Button
            variant="ghost"
            onClick={onReset}
            className="h-9 px-3 text-xs font-semibold gap-1 text-muted-foreground hover:text-foreground hover:bg-muted/50 border border-transparent hover:border-border"
          >
            Limpiar filtros
            <X className="h-3 w-3" />
          </Button>
        )}
      </div>
    </EnterpriseToolbar>
  );
}
