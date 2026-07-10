import { Controller } from "react-hook-form";
import { PROVIDERS } from "@/lib/constants/providers";
import { Label } from "@/components/ui/label";
import { RefreshCw } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface ProviderSelectProps {
  control: any;
  name: string;
  label: string;
  placeholder?: string;
  disabled?: boolean;
  loading?: boolean;
  required?: boolean;
  error?: string;
  helperText?: string;
}

export function ProviderSelect({
  control,
  name,
  label,
  placeholder = "Seleccionar proveedor...",
  disabled = false,
  loading = false,
  required = false,
  error,
  helperText,
}: ProviderSelectProps) {
  const isInputDisabled = disabled || loading;

  return (
    <div className="space-y-2 select-none">
      <Label htmlFor={name} className="text-sm font-semibold text-foreground">
        {label}
        {required && <span className="text-destructive ml-1">*</span>}
      </Label>
      <Controller
        name={name}
        control={control}
        render={({ field }) => (
          <div className="relative">
            <Select
              value={field.value ?? ""}
              onValueChange={field.onChange}
              disabled={isInputDisabled}
            >
              <SelectTrigger
                id={name}
                aria-invalid={!!error}
                aria-describedby={error ? `${name}-error` : helperText ? `${name}-helper` : undefined}
                className="h-10 w-full focus:ring-1 focus:ring-ring border-input bg-background"
              >
                <SelectValue placeholder={loading ? "Cargando..." : placeholder} />
              </SelectTrigger>
              <SelectContent>
                {PROVIDERS.map((prov) => (
                  <SelectItem key={prov.value} value={prov.value}>
                    {prov.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {loading && (
              <div className="absolute right-9 top-3 pointer-events-none">
                <RefreshCw className="h-4 w-4 animate-spin text-muted-foreground" />
              </div>
            )}
          </div>
        )}
      />
      {error && (
        <p
          id={`${name}-error`}
          className="text-xs font-semibold text-destructive animate-in fade-in duration-200"
          role="alert"
        >
          {error}
        </p>
      )}
      {!error && helperText && (
        <p
          id={`${name}-helper`}
          className="text-xs text-muted-foreground animate-in fade-in duration-200"
        >
          {helperText}
        </p>
      )}
    </div>
  );
}
