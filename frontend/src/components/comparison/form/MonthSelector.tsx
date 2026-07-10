import { Controller } from "react-hook-form";
import { Label } from "@/components/ui/label";
import { RefreshCw } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface MonthSelectorProps {
  control: any;
  name: string;
  label: string;
  disabled?: boolean;
  loading?: boolean;
  required?: boolean;
  error?: string;
  helperText?: string;
}

const YEARS = ["2024", "2025", "2026", "2027"];
const MONTHS = [
  { value: "01", label: "Enero" },
  { value: "02", label: "Febrero" },
  { value: "03", label: "Marzo" },
  { value: "04", label: "Abril" },
  { value: "05", label: "Mayo" },
  { value: "06", label: "Junio" },
  { value: "07", label: "Julio" },
  { value: "08", label: "Agosto" },
  { value: "09", label: "Septiembre" },
  { value: "10", label: "Octubre" },
  { value: "11", label: "Noviembre" },
  { value: "12", label: "Diciembre" },
];

export function MonthSelector({
  control,
  name,
  label,
  disabled = false,
  loading = false,
  required = false,
  error,
  helperText,
}: MonthSelectorProps) {
  const isInputDisabled = disabled || loading;

  return (
    <div className="space-y-2 select-none">
      <Label className="text-sm font-semibold text-foreground">
        {label}
        {required && <span className="text-destructive ml-1">*</span>}
      </Label>
      <Controller
        name={name}
        control={control}
        render={({ field }) => {
          // Parse value YYYY-MM-01
          const currentValue = field.value ?? "";
          const [currentYear, currentMonth] = currentValue
            ? currentValue.split("-")
            : ["", ""];

          const handleYearChange = (year: string) => {
            const month = currentMonth || "01";
            field.onChange(`${year}-${month}-01`);
          };

          const handleMonthChange = (month: string) => {
            const year = currentYear || "2025";
            field.onChange(`${year}-${month}-01`);
          };

          return (
            <div className="flex gap-2 relative">
              {/* Year Select */}
              <div className="flex-1">
                <Select
                  value={currentYear || undefined}
                  onValueChange={handleYearChange}
                  disabled={isInputDisabled}
                >
                  <SelectTrigger
                    aria-label={`Seleccionar año para ${label}`}
                    aria-invalid={!!error}
                    className="h-10 focus:ring-1 focus:ring-ring border-input bg-background"
                  >
                    <SelectValue placeholder="Año" />
                  </SelectTrigger>
                  <SelectContent side="bottom">
                    {YEARS.map((y) => (
                      <SelectItem key={y} value={y}>
                        {y}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* Month Select */}
              <div className="flex-1">
                <Select
                  value={currentMonth || undefined}
                  onValueChange={handleMonthChange}
                  disabled={isInputDisabled}
                >
                  <SelectTrigger
                    aria-label={`Seleccionar mes para ${label}`}
                    aria-invalid={!!error}
                    className="h-10 focus:ring-1 focus:ring-ring border-input bg-background"
                  >
                    <SelectValue placeholder="Mes" />
                  </SelectTrigger>
                  <SelectContent side="bottom">
                    {MONTHS.map((m) => (
                      <SelectItem key={m.value} value={m.value}>
                        {m.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {loading && (
                <div className="absolute right-9 top-3 pointer-events-none">
                  <RefreshCw className="h-4 w-4 animate-spin text-muted-foreground" />
                </div>
              )}
            </div>
          );
        }}
      />
      {error && (
        <p
          className="text-xs font-semibold text-destructive animate-in fade-in duration-200"
          role="alert"
        >
          {error}
        </p>
      )}
      {!error && helperText && (
        <p className="text-xs text-muted-foreground animate-in fade-in duration-200">
          {helperText}
        </p>
      )}
    </div>
  );
}
