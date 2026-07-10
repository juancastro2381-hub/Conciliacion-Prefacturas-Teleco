"use client";

import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useCreateComparison } from "@/lib/hooks/useComparisons";
import { notify } from "@/lib/services/notify";
import { ComparisonMapper } from "@/lib/mappers/comparison.mapper";
import { createComparisonNavigation } from "@/lib/services/comparisonNavigation";
import { comparisonSchema, ComparisonFormValues } from "@/lib/schemas/comparison.schema";
import { FormCard, FormSection, FormGrid } from "@/components/ui/form-layout";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ProviderSelect } from "./ProviderSelect";
import { MonthSelector } from "./MonthSelector";
import { FormActions } from "./FormActions";

export function ComparisonForm() {
  const router = useRouter();
  const createMutation = useCreateComparison();
  const nav = createComparisonNavigation(router);

  const {
    register,
    handleSubmit,
    control,
    formState: { errors },
  } = useForm<ComparisonFormValues>({
    resolver: zodResolver(comparisonSchema),
    defaultValues: {
      name: "",
      provider: undefined,
      month_previous: "",
      month_current: "",
    },
  });

  const onSubmit = (values: ComparisonFormValues) => {
    // 3. Map form UI values to API payload contracts
    const payload = ComparisonMapper.toCreateRequest(values);

    createMutation.mutate(payload, {
      onSuccess: () => {
        notify.comparison.created();
        // 4. Centralized routing navigation
        nav.goToList();
      },
      onError: () => {
        notify.comparison.createFailed();
      },
    });
  };

  const isFormDisabled = createMutation.isPending;

  return (
    <FormCard>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <FormSection
          title="Configuración de Período"
          description="Especifique el nombre, el proveedor y el rango de facturación para realizar la comparación de prefacturas."
        >
          <div className="space-y-5">
            {/* Comparison Name */}
            <div className="space-y-2">
              <Label htmlFor="name" className="text-sm font-semibold text-foreground">
                Nombre de la Comparación <span className="text-destructive ml-0.5">*</span>
              </Label>
              <Input
                id="name"
                placeholder="Ej: Comparación Claro Julio 2024"
                disabled={isFormDisabled}
                {...register("name")}
                aria-invalid={!!errors.name}
                aria-describedby={errors.name ? "name-error" : undefined}
                className="h-10 w-full focus-visible:ring-1 focus-visible:ring-ring border-input bg-background"
              />
              {errors.name && (
                <p
                  id="name-error"
                  className="text-xs font-semibold text-destructive animate-in fade-in duration-200"
                  role="alert"
                >
                  {errors.name.message}
                </p>
              )}
            </div>

            {/* Provider Select */}
            <ProviderSelect
              control={control}
              name="provider"
              label="Proveedor"
              required
              disabled={isFormDisabled}
              error={errors.provider?.message}
            />

            {/* Month Selectors grid */}
            <FormGrid>
              <MonthSelector
                control={control}
                name="month_previous"
                label="Mes Anterior"
                required
                disabled={isFormDisabled}
                error={errors.month_previous?.message}
              />

              <MonthSelector
                control={control}
                name="month_current"
                label="Mes Actual"
                required
                disabled={isFormDisabled}
                error={errors.month_current?.message}
              />
            </FormGrid>
          </div>
        </FormSection>

        {/* Action buttons (Submit and Cancel) */}
        <FormActions isPending={isFormDisabled} />
      </form>
    </FormCard>
  );
}
