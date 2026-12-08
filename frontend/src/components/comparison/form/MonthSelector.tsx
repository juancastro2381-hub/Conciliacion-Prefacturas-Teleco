import { useState } from "react";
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
import {
  SPANISH_MONTHS,
  getDynamicYears,
  isFuturePeriod,
} from "@/lib/periodGovernance";

interface MonthSelectorProps {
  control: any;
  name: string;
  label: string;
  disabled?: boolean;
  loading?: boolean;
  required?: boolean;
  error?: string;
  helperText?: string;
  onValueChange?: (nextIso: string) => void;
  referenceDate?: Date;
}

export function MonthSelector({
  control,
  name,
  label,
  disabled = false,
  loading = false,
  required = false,
  error,
  helperText,
  onValueChange,
  referenceDate,
}: MonthSelectorProps) {
  const isInputDisabled = disabled || loading;
  const now = referenceDate ?? new Date();
  const years = getDynamicYears(now);
  const yearItems = years.map((y) => ({ value: y, label: y }));
  const currentCalendarYear = String(now.getFullYear());
  const currentCalendarMonthNum = now.getMonth() + 1;
  const [draftYear, setDraftYear] = useState<string>("");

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
          const currentValue = typeof field.value === "string" ? field.value : "";
          const [valueYear, valueMonth] = currentValue
            ? currentValue.split("-")
            : ["", ""];

          const effectiveYear = valueYear || draftYear;
          const effectiveMonth = valueMonth;

          const emitValue = (nextIso: string) => {
            setDraftYear("");
            if (onValueChange) {
              onValueChange(nextIso);
            } else {
              field.onChange(nextIso);
            }
          };

          const handleYearChange = (yearStr: string) => {
            if (!yearStr) return;
            if (!valueMonth) {
              setDraftYear(yearStr);
              return;
            }
            const yrNum = Number.parseInt(yearStr, 10);
            let targetMonth = valueMonth;
            const moNum = Number.parseInt(targetMonth, 10);
            if (isFuturePeriod(yrNum, moNum, now)) {
              targetMonth = String(currentCalendarMonthNum).padStart(2, "0");
            }
            emitValue(`${yearStr}-${targetMonth}-01`);
          };

          const handleMonthChange = (monthStr: string) => {
            if (!monthStr) return;
            const moNum = Number.parseInt(monthStr, 10);
            let targetYear = effectiveYear;
            if (!targetYear) {
              targetYear = isFuturePeriod(now.getFullYear(), moNum, now)
                ? String(now.getFullYear() - 1)
                : currentCalendarYear;
            } else {
              const yrNum = Number.parseInt(targetYear, 10);
              if (isFuturePeriod(yrNum, moNum, now)) {
                return;
              }
            }
            emitValue(`${targetYear}-${monthStr}-01`);
          };

          const parsedYearNum = effectiveYear ? Number.parseInt(effectiveYear, 10) : now.getFullYear();

          return (
            <div className="flex gap-2 relative">
              {/* Year Select (dinámico sin años futuros, siempre controlado) */}
              <div className="flex-1">
                <Select
                  items={yearItems}
                  value={effectiveYear || null}
                  onValueChange={(val) => {
                    if (val) handleYearChange(val);
                  }}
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
                    {years.map((y) => (
                      <SelectItem key={y} value={y}>
                        {y}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* Month Select (meses futuros bloqueados, siempre controlado) */}
              <div className="flex-1">
                <Select
                  items={SPANISH_MONTHS}
                  value={effectiveMonth || null}
                  onValueChange={(val) => {
                    if (val) handleMonthChange(val);
                  }}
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
                    {SPANISH_MONTHS.map((m) => {
                      const mNum = Number.parseInt(m.value, 10);
                      const isDisabledMonth = effectiveYear
                        ? isFuturePeriod(parsedYearNum, mNum, now)
                        : false;
                      return (
                        <SelectItem key={m.value} value={m.value} disabled={isDisabledMonth}>
                          {m.label}
                        </SelectItem>
                      );
                    })}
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
