"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Calendar, ExternalLink, Loader2, Sparkles } from "lucide-react";

import { ProviderSelect } from "@/components/comparison/form/ProviderSelect";
import { MonthSelector } from "@/components/comparison/form/MonthSelector";
import { Input } from "@/components/ui/input";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterprisePanel } from "@/components/ui/enterprise/EnterprisePanel";
import { EnterpriseAlert } from "@/components/ui/enterprise/EnterpriseAlert";
import { ApiClientError } from "@/lib/api/client";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";
import { formatMonthYear, formatPeriodRange, getProviderLabel } from "@/lib/formatters";
import {
  comparisonSchema,
  type ComparisonFormValues,
} from "@/lib/schemas/comparison.schema";
import {
  buildSuggestedComparisonName,
  derivePreviousMonthIso,
  detectNameYearMismatch,
  isAnnualCrossoverPeriod,
} from "@/lib/periodGovernance";

interface DuplicateConflictInfo {
  message: string;
  existingComparisonId?: string;
  existingStatus?: string;
  existingName?: string;
  provider?: string;
  monthPrevious?: string;
  monthCurrent?: string;
}

export function ComparisonForm() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [duplicateConflict, setDuplicateConflict] = useState<DuplicateConflictInfo | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const isSubmittingRef = useRef(false);

  const {
    register,
    handleSubmit,
    control,
    watch,
    setValue,
    trigger,
    clearErrors,
    formState: { errors },
  } = useForm<ComparisonFormValues>({
    resolver: zodResolver(comparisonSchema),
    defaultValues: {
      name: "",
      provider: undefined,
      month_previous: "",
      month_current: "",
    },
    mode: "onChange",
  });

  const nameValue = watch("name");
  const providerValue = watch("provider");
  const monthPrevValue = watch("month_previous");
  const monthCurrValue = watch("month_current");

  // Limpiar errores de envío previo cuando cambia el paso, proveedor o período
  useEffect(() => {
    setDuplicateConflict(null);
    setSubmitError(null);
  }, [step, providerValue, monthPrevValue, monthCurrValue]);

  // Derivar automáticamente month_previous consecutivo cuando cambia month_current
  useEffect(() => {
    const derived = derivePreviousMonthIso(monthCurrValue);
    if (derived && derived !== monthPrevValue) {
      setValue("month_previous", derived, { shouldValidate: false });
      void trigger(["month_previous", "month_current"]);
    } else if (!monthCurrValue && monthPrevValue) {
      setValue("month_previous", "", { shouldValidate: false });
    }
  }, [monthCurrValue, monthPrevValue, setValue, trigger]);

  const handleCurrentMonthChange = (nextMonthCurrent: string) => {
    const derivedPrevious = derivePreviousMonthIso(nextMonthCurrent) ?? "";
    setValue("month_previous", derivedPrevious, {
      shouldValidate: false,
      shouldDirty: true,
    });
    setValue("month_current", nextMonthCurrent, {
      shouldValidate: false,
      shouldDirty: true,
      shouldTouch: true,
    });
    if (derivedPrevious && nextMonthCurrent) {
      clearErrors(["month_previous", "month_current"]);
    }
    void trigger(["month_previous", "month_current"]);
  };

  const isCrossover = isAnnualCrossoverPeriod(monthPrevValue, monthCurrValue);
  const nameYearWarning = detectNameYearMismatch(
    nameValue || "",
    monthPrevValue,
    monthCurrValue
  );
  const providerDisplay = providerValue ? getProviderLabel(providerValue) : "";
  const suggestedName = buildSuggestedComparisonName(
    providerDisplay,
    monthPrevValue,
    monthCurrValue
  );

  const handleApplySuggestedName = () => {
    if (!suggestedName) return;
    setValue("name", suggestedName, { shouldValidate: true, shouldDirty: true });
  };

  const handleNextStep = async (event?: React.MouseEvent<HTMLButtonElement>) => {
    event?.preventDefault();
    event?.stopPropagation();

    let fieldsToValidate: ("name" | "provider" | "month_previous" | "month_current")[] = [];
    if (step === 1) {
      fieldsToValidate = ["name", "provider"];
    } else if (step === 2) {
      fieldsToValidate = ["month_previous", "month_current"];
    }

    const isValid = await trigger(fieldsToValidate);
    if (isValid) {
      setStep((prev) => Math.min(prev + 1, 3));
    } else {
      notify.error("Por favor, complete los campos obligatorios correctamente.");
    }
  };

  const handlePrevStep = () => {
    setStep((prev) => Math.max(prev - 1, 1));
  };

  const onSubmit = async (values: ComparisonFormValues) => {
    if (step !== 3 || isSubmittingRef.current) {
      return;
    }
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setDuplicateConflict(null);
    setSubmitError(null);
    try {
      const response = await ComparisonService.createComparison({
        name: values.name,
        provider: values.provider as any,
        month_previous: values.month_previous,
        month_current: values.month_current,
      });
      notify.success("Comparación en borrador creada exitosamente.");
      router.push(`/comparisons/${response.id}`);
    } catch (err: unknown) {
      if (err instanceof ApiClientError) {
        if (err.status === 409) {
          const data = err.data ?? {};
          const existingId =
            typeof data.existing_comparison_id === "string"
              ? data.existing_comparison_id
              : undefined;
          const existingStatus =
            typeof data.existing_status === "string"
              ? data.existing_status
              : undefined;
          const existingName =
            typeof data.existing_name === "string"
              ? data.existing_name
              : undefined;
          const conflictProvider =
            typeof data.provider === "string" ? data.provider : values.provider;
          const conflictPrev =
            typeof data.month_previous === "string"
              ? data.month_previous
              : values.month_previous;
          const conflictCurr =
            typeof data.month_current === "string"
              ? data.month_current
              : values.month_current;

          setDuplicateConflict({
            message: err.detail,
            existingComparisonId: existingId,
            existingStatus,
            existingName,
            provider: conflictProvider,
            monthPrevious: conflictPrev,
            monthCurrent: conflictCurr,
          });
          notify.error(err.detail);
        } else {
          setSubmitError(err.detail);
          notify.error(err.detail);
        }
      } else {
        const msg =
          "No se pudo conectar con el servidor de conciliación. Verifique que el servicio backend esté disponible e intente nuevamente.";
        setSubmitError(msg);
        notify.error(msg);
      }
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  };

  const handleFormSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    if (step !== 3) {
      event.preventDefault();
      return;
    }
    void handleSubmit(onSubmit)(event);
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
          <form onSubmit={handleFormSubmit} className="space-y-6 text-body">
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
                <div>
                  <h3 className="text-h3 font-bold text-foreground">Paso 2: Período a Auditar</h3>
                  <p className="text-body-sm text-muted-foreground mt-1">
                    Seleccione únicamente el mes actual a auditar. El mes anterior se deriva automáticamente como el mes calendario inmediatamente previo.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-start">
                  <MonthSelector
                    control={control}
                    name="month_current"
                    label="Mes Actual a Auditar"
                    required
                    disabled={isFormDisabled}
                    error={errors.month_current?.message}
                    onValueChange={handleCurrentMonthChange}
                    helperText="Solo períodos mensuales válidos hasta el mes en curso."
                  />

                  <div className="space-y-2 select-none">
                    <span className="text-sm font-semibold text-foreground block">
                      Mes Anterior (Derivado automáticamente)
                    </span>
                    <div className="h-10 px-3 rounded-md border border-border/70 bg-muted/30 flex items-center justify-between text-body-sm font-semibold text-foreground">
                      <span className="flex items-center gap-2">
                        <Calendar className="h-4 w-4 text-primary shrink-0" />
                        {monthPrevValue ? formatMonthYear(monthPrevValue) : "Pendiente de mes actual"}
                      </span>
                      {monthPrevValue && (
                        <span className="text-caption font-mono text-muted-foreground">
                          {monthPrevValue}
                        </span>
                      )}
                    </div>
                    {errors.month_previous ? (
                      <p className="text-xs font-semibold text-destructive" role="alert">
                        {errors.month_previous.message}
                      </p>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        Garantiza comparación estricta de meses consecutivos.
                      </p>
                    )}
                  </div>
                </div>

                {suggestedName && nameValue !== suggestedName && (
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-lg bg-muted/20 border border-border/60 text-caption">
                    <span className="text-muted-foreground">
                      Nombre sugerido: <strong className="text-foreground">{suggestedName}</strong>
                    </span>
                    <button
                      type="button"
                      onClick={handleApplySuggestedName}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-primary/10 hover:bg-primary/15 text-primary font-bold border border-primary/20 transition-colors cursor-pointer shrink-0"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Aplicar al nombre
                    </button>
                  </div>
                )}

                {nameYearWarning && (
                  <EnterpriseAlert
                    type="warning"
                    title="Posible discrepancia entre nombre y período"
                    description={nameYearWarning}
                  />
                )}

                {isCrossover && (
                  <EnterpriseAlert
                    type="warning"
                    title="Cruce de Vigencia Anual Detectado (Diciembre → Enero)"
                    description="Se detectó un cruce consecutivo entre diciembre y enero del año siguiente. El motor aplicará la tasa anual vigente configurada para el proveedor."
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
                {nameYearWarning && (
                  <EnterpriseAlert
                    type="warning"
                    title="Verifique el nombre del proceso"
                    description={nameYearWarning}
                  />
                )}
                <div className="bg-muted/30 p-4 rounded-xl border border-border/60 space-y-3 text-body-sm leading-normal">
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Nombre:</span>
                    <span className="font-bold text-foreground">{nameValue}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Operador:</span>
                    <span className="font-bold text-foreground">{providerDisplay || providerValue}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Mes Anterior:</span>
                    <span className="font-bold text-foreground">{formatMonthYear(monthPrevValue)}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground">Mes Actual:</span>
                    <span className="font-bold text-foreground">{formatMonthYear(monthCurrValue)}</span>
                  </div>
                  {isCrossover && (
                    <div className="flex justify-between text-emerald-600 font-bold">
                      <span>Cruce de Vigencia (Dic → Ene):</span>
                      <span>Sí (Tasa anual aplicable)</span>
                    </div>
                  )}
                </div>

                {duplicateConflict && (
                  <div className="space-y-3" role="alert" data-testid="duplicate-conflict-alert">
                    <EnterpriseAlert
                      type="warning"
                      title="Comparación ya existente para este proveedor y período"
                      description={duplicateConflict.message}
                    />
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-body-sm">
                      <div className="space-y-0.5">
                        <p className="font-bold text-foreground">
                          {duplicateConflict.existingName || "Comparación activa registrada"}
                        </p>
                        <p className="text-caption text-muted-foreground">
                          Proveedor: <strong>{duplicateConflict.provider}</strong>
                          {duplicateConflict.monthPrevious && duplicateConflict.monthCurrent && (
                            <>
                              {" · "}Período:{" "}
                              <strong>
                                {formatMonthYear(duplicateConflict.monthPrevious)} →{" "}
                                {formatMonthYear(duplicateConflict.monthCurrent)}
                              </strong>
                            </>
                          )}
                          {duplicateConflict.existingStatus && (
                            <>
                              {" · "}Estado: <strong>{duplicateConflict.existingStatus}</strong>
                            </>
                          )}
                        </p>
                      </div>
                      {duplicateConflict.existingComparisonId && (
                        <Link
                          href={`/comparisons/${duplicateConflict.existingComparisonId}`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary text-primary-foreground font-bold text-caption hover:bg-primary/90 transition-colors shrink-0"
                        >
                          Ver comparación existente
                          <ExternalLink className="h-3.5 w-3.5" />
                        </Link>
                      )}
                    </div>
                  </div>
                )}

                {submitError && (
                  <div role="alert" data-testid="submit-error-alert">
                    <EnterpriseAlert
                      type="error"
                      title="No se pudo crear la comparación"
                      description={submitError}
                    />
                  </div>
                )}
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
                  key="wizard-next-button"
                  type="button"
                  onClick={handleNextStep}
                  disabled={isFormDisabled}
                  className="flex items-center gap-1.5 px-4 py-2 bg-primary hover:bg-primary/95 text-primary-foreground font-bold rounded-lg text-body-sm transition-all hover:scale-[1.01] active:scale-[0.99] disabled:opacity-50"
                >
                  Siguiente
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              ) : (
                <button
                  key="wizard-submit-button"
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
            <p className="font-bold text-primary mt-0.5">{providerDisplay || "No seleccionado"}</p>
          </div>
          <div className="h-px bg-border/40" />
          <div>
            <span className="font-bold text-muted-foreground uppercase text-caption block">Fechas del Período</span>
            <p className="text-foreground font-bold mt-0.5">
              {monthPrevValue || monthCurrValue
                ? formatPeriodRange(monthPrevValue, monthCurrValue)
                : "Por definir"}
            </p>
          </div>
          <div className="h-px bg-border/40" />
          <div className="bg-primary/[0.02] border border-primary/5 p-3 rounded-lg text-body-sm leading-normal text-muted-foreground">
            <span className="font-bold text-foreground flex items-center gap-1 mb-1">
              💡 Guía del Analista
            </span>
            Seleccione el proveedor y el mes actual a auditar. El sistema derivará el mes anterior consecutivo y bloqueará períodos futuros o duplicados activos.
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
