"use client";

import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Loader2, PlusCircle } from "lucide-react";

import { ProviderSelect } from "@/components/comparison/form/ProviderSelect";
import { MonthSelector } from "@/components/comparison/form/MonthSelector";
import { Input } from "@/components/ui/input";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterprisePanel } from "@/components/ui/enterprise/EnterprisePanel";
import { EnterpriseAlert } from "@/components/ui/enterprise/EnterpriseAlert";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";
import { PROVIDER_LABELS } from "@/types/comparison";

// Esquema de validación usando Zod
const comparisonSchema = z.object({
  name: z.string().min(3, "El nombre debe tener al menos 3 caracteres.").max(100),
  provider: z.string().min(1, "Debe seleccionar un proveedor."),
  month_previous: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Formato de mes anterior inválido (YYYY-MM-DD)."),
  month_current: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Formato de mes actual inválido (YYYY-MM-DD)."),
}).refine(
  (data) => {
    // Validar que mes_anterior < mes_actual
    const prev = new Date(data.month_previous);
    const curr = new Date(data.month_current);
    return prev < curr;
  },
  {
    message: "El mes anterior debe ser menor que el mes actual.",
    path: ["month_current"],
  }
);

type ComparisonFormValues = z.infer<typeof comparisonSchema>;

export function ComparisonForm() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    control,
    watch,
    trigger,
    formState: { errors },
  } = useForm<ComparisonFormValues>({
    resolver: zodResolver(comparisonSchema),
    defaultValues: {
      name: "",
      provider: "",
      month_previous: "",
      month_current: "",
    },
    mode: "onChange",
  });

  const nameValue = watch("name");
  const providerValue = watch("provider");
  const monthPrevValue = watch("month_previous");
  const monthCurrValue = watch("month_current");

  // Validar si es cruce de vigencia (Diciembre a Enero)
  let isCrossover = false;
  if (monthPrevValue && monthCurrValue) {
    const prevMonth = monthPrevValue.substring(5, 7);
    const currMonth = monthCurrValue.substring(5, 7);
    if (prevMonth === "12" && currMonth === "01") {
      isCrossover = true;
    }
  }

  const handleNextStep = async () => {
    let fieldsToValidate: ("name" | "provider" | "month_previous" | "month_current")[] = [];
    if (step === 1) {
      fieldsToValidate = ["name", "provider"];
    } else if (step === 2) {
      fieldsToValidate = ["month_previous", "month_current"];
    }

    const isValid = await trigger(fieldsToValidate);
    if (isValid) {
      setStep((prev) => prev + 1);
    } else {
      notify.error("Por favor, complete los campos obligatorios correctamente.");
    }
  };

  const handlePrevStep = () => {
    setStep((prev) => prev - 1);
  };

  const onSubmit = async (values: ComparisonFormValues) => {
    setIsSubmitting(true);
    try {
      const response = await ComparisonService.createComparison({
        name: values.name,
        provider: values.provider as any,
        month_previous: values.month_previous,
        month_current: values.month_current,
      });
      notify.success("Comparación en borrador creada exitosamente.");
      router.push(`/comparisons/${response.id}`);
    } catch (err: any) {
      console.error(err);
      notify.error(err.detail || "Falla al crear el registro de comparación.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const isFormDisabled = isSubmitting;

  return (
    <div className="flex flex-col lg:flex-row items-stretch gap-6 min-h-[460px]">
      {/* Columna Izquierda: Formulario */}
      <div className="flex-1 space-y-6">
        {/* Wizard Steps Progress Indicator */}
        <div className="flex items-center justify-between bg-card border border-border/80 rounded-xl p-4 select-none">
          <div className="flex items-center gap-3">
            {[1, 2, 3].map((s) => (
              <React.Fragment key={s}>
                <div
                  className={cn(
                    "w-6 h-6 rounded-full flex items-center justify-center text-caption font-bold border transition-all",
                    step === s
                      ? "bg-primary border-primary text-primary-foreground font-black shadow-2xs"
                      : step > s
                      ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-600 font-bold"
                      : "bg-muted border-border text-muted-foreground"
                  )}
                >
                  {s}
                </div>
                {s < 3 && <div className="w-8 h-px bg-border/60" />}
              </React.Fragment>
            ))}
          </div>
          <span className="text-caption text-muted-foreground font-semibold">
            Paso {step} de 3
          </span>
        </div>

        <EnterpriseCard>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6 text-body">
            {/* Paso 1 */}
            {step === 1 && (
              <div className="space-y-5 animate-in fade-in duration-200">
                <h3 className="text-h3 font-bold text-foreground">Paso 1: Datos de Identificación</h3>
                
                <div className="space-y-1.5 text-left">
                  <label htmlFor="name" className="text-body font-bold text-muted-foreground">
                    Nombre del Proceso de Conciliación
                  </label>
                  <Input
                    id="name"
                    placeholder="Ej: Comparación Claro Enero 2026 vs Diciembre 2025"
                    disabled={isFormDisabled}
                    {...register("name")}
                    className="h-10 w-full bg-background border-border text-body"
                  />
                  {errors.name && (
                    <p className="text-caption font-bold text-destructive" role="alert">
                      {errors.name.message}
                    </p>
                  )}
                </div>

                <ProviderSelect
                  control={control}
                  name="provider"
                  label="Proveedor de Telecomunicaciones"
                  required
                  disabled={isFormDisabled}
                  error={errors.provider?.message}
                />
              </div>
            )}

            {/* Paso 2 */}
            {step === 2 && (
              <div className="space-y-5 animate-in fade-in duration-200">
                <h3 className="text-h3 font-bold text-foreground">Paso 2: Rango del Período</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <MonthSelector
                    control={control}
                    name="month_previous"
                    label="Mes Anterior (Diciembre o de Referencia)"
                    required
                    disabled={isFormDisabled}
                    error={errors.month_previous?.message}
                  />

                  <MonthSelector
                    control={control}
                    name="month_current"
                    label="Mes Actual (Enero o en curso)"
                    required
                    disabled={isFormDisabled}
                    error={errors.month_current?.message}
                  />
                </div>

                {isCrossover && (
                  <EnterpriseAlert
                    type="warning"
                    title="Ajuste Tarifario Parametrizado Activo"
                    description="Se detectó una comparación Diciembre → Enero. El motor de conciliación buscará automáticamente las tarifas de vigencia anual digitalizadas en base de datos para PASS."
                  />
                )}
              </div>
            )}

            {/* Paso 3 */}
            {step === 3 && (
              <div className="space-y-5 animate-in fade-in duration-200">
                <h3 className="text-h3 font-bold text-foreground">Paso 3: Verificar y Confirmar</h3>
                <p className="text-body-sm text-muted-foreground leading-relaxed">
                  Verifique los parámetros ingresados. Una vez creada la comparación en borrador, podrá cargar los archivos correspondientes (prefacturas y backup de novedades).
                </p>
                <div className="bg-muted/30 p-4 rounded-xl border border-border/60 space-y-3 text-body-sm leading-normal">
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Nombre:</span>
                    <span className="font-bold text-foreground">{nameValue}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Operador:</span>
                    <span className="font-bold text-foreground">{(PROVIDER_LABELS as any)[providerValue] || providerValue}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Mes Anterior:</span>
                    <span className="font-bold text-foreground font-mono">{monthPrevValue}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Mes Actual:</span>
                    <span className="font-bold text-foreground font-mono">{monthCurrValue}</span>
                  </div>
                  {isCrossover && (
                    <div className="flex justify-between text-emerald-600 font-bold">
                      <span>Cruce de Vigencia (Dic → Ene):</span>
                      <span>Sí (Tasa de ajuste aplicable)</span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Botones de Navegación del Wizard */}
            <div className="flex justify-between items-center pt-4 border-t border-border/40">
              {step > 1 ? (
                <button
                  type="button"
                  onClick={handlePrevStep}
                  disabled={isFormDisabled}
                  className="flex items-center gap-1.5 px-4 py-2 border border-border hover:bg-muted text-foreground font-bold rounded-lg text-body-sm transition-colors"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  Atrás
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => router.push("/comparisons")}
                  className="px-4 py-2 border border-destructive/20 hover:bg-destructive/[0.04] text-destructive hover:text-destructive/95 font-bold rounded-lg text-body-sm transition-colors"
                >
                  Cancelar
                </button>
              )}

              {step < 3 ? (
                <button
                  type="button"
                  onClick={handleNextStep}
                  className="flex items-center gap-1.5 px-4 py-2 bg-primary hover:bg-primary/95 text-primary-foreground font-bold rounded-lg text-body-sm transition-all hover:scale-[1.01] active:scale-[0.99]"
                >
                  Siguiente
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={isFormDisabled}
                  className="flex items-center gap-1.5 px-5 py-2 bg-primary hover:bg-primary/95 text-primary-foreground font-bold rounded-lg text-body-sm transition-all hover:scale-[1.01] active:scale-[0.99] disabled:opacity-50"
                >
                  {isFormDisabled && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Crear Comparación
                </button>
              )}
            </div>
          </form>
        </EnterpriseCard>
      </div>

      {/* Columna Derecha: Panel Resumen Dinámico en Tiempo Real */}
      <EnterprisePanel title="Resumen Configuración" isOpen={true}>
        <div className="space-y-4 text-body">
          <div>
            <span className="font-bold text-muted-foreground uppercase text-caption block">Nombre de comparación</span>
            <p className="font-bold text-foreground break-words mt-0.5">{nameValue || "No definido"}</p>
          </div>
          <div className="h-px bg-border/40" />
          <div>
            <span className="font-bold text-muted-foreground uppercase text-caption block">Proveedor seleccionado</span>
            <p className="font-bold text-primary mt-0.5">{providerValue ? ((PROVIDER_LABELS as any)[providerValue] || providerValue) : "No seleccionado"}</p>
          </div>
          <div className="h-px bg-border/40" />
          <div>
            <span className="font-bold text-muted-foreground uppercase text-caption block">Fechas del Período</span>
            <p className="font-mono text-foreground font-bold mt-0.5">
              {monthPrevValue ? `${monthPrevValue}` : "Dic"} → {monthCurrValue ? `${monthCurrValue}` : "Ene"}
            </p>
          </div>
          <div className="h-px bg-border/40" />
          <div className="bg-primary/[0.02] border border-primary/5 p-3 rounded-lg text-body-sm leading-normal text-muted-foreground">
            <span className="font-bold text-foreground flex items-center gap-1 mb-1">
              💡 Guía del Analista
            </span>
            Defina el proveedor y meses correctos. El sistema validará que el mes anterior sea menor al mes actual antes de habilitar el siguiente paso.
          </div>
        </div>
      </EnterprisePanel>
    </div>
  );
}

// Helper simple para CN classes
function cn(...classes: any[]) {
  return classes.filter(Boolean).join(" ");
}
