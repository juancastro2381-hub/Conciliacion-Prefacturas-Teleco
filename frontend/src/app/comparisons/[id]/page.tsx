"use client";

import { use, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  RefreshCw,
  CheckCircle2,
  Clock,
  Shield,
  Play,
  Loader2,
  Lock
} from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { MainLayout } from "@/components/layout/MainLayout";
import { useComparison } from "@/lib/hooks/useComparisons";
import { ComparisonDetailHeader } from "@/components/comparison/detail/ComparisonDetailHeader";
import { ComparisonDetailTimeline } from "@/components/comparison/detail/ComparisonDetailTimeline";
import { ComparisonDetailFiles } from "@/components/comparison/detail/ComparisonDetailFiles";
import { ComparisonDetailSkeleton } from "@/components/comparison/detail/ComparisonDetailSkeleton";
import { ComparisonDetailExecutiveSummary } from "@/components/comparison/detail/ComparisonDetailExecutiveSummary";
import { ComparisonCalculationSnapshot } from "@/components/comparison/detail/ComparisonCalculationSnapshot";
import { ComparisonServiceCard } from "@/components/comparison/detail/ComparisonServiceCard";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { EnterpriseAlert } from "@/components/ui/enterprise/EnterpriseAlert";
import { ComparisonStatus } from "@/types/comparison";
import { MESSAGES } from "@/lib/constants/messages";
import { ROUTES } from "@/lib/constants/routes";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";
import { formatPeriodRange, getProviderLabel } from "@/lib/formatters";

interface PageProps {
  params: Promise<{ id: string }>;
}

export default function ComparisonDetailPage({ params }: PageProps) {
  const router = useRouter();
  const { id: comparisonId } = use(params);

  const { data: comparison, isLoading, isError, refetch, isRefetching } = useComparison(comparisonId);
  const [calculating, setCalculating] = useState(false);
  const [confirmCalculateOpen, setConfirmCalculateOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [showAuditRulesMode, setShowAuditRulesMode] = useState(false);
  const [serviceStatusFilter, setServiceStatusFilter] = useState<"ALL" | "FAIL" | "PASS">("ALL");

  // Claves de servicios auditados (excluyendo metadatos privados _trace y _snapshot) — antes de returns condicionales
  const resultsKeys = useMemo(
    () => Object.keys(comparison?.results || {}).filter((k) => !k.startsWith("_")),
    [comparison?.results]
  );
  const failServiceCount = resultsKeys.filter(
    (k) => comparison?.results?.[k]?.status !== "PASS"
  ).length;
  const passServiceCount = resultsKeys.length - failServiceCount;
  const filteredResultsKeys = useMemo(() => {
    if (serviceStatusFilter === "FAIL") {
      return resultsKeys.filter((k) => comparison?.results?.[k]?.status !== "PASS");
    }
    if (serviceStatusFilter === "PASS") {
      return resultsKeys.filter((k) => comparison?.results?.[k]?.status === "PASS");
    }
    return resultsKeys;
  }, [comparison?.results, resultsKeys, serviceStatusFilter]);

  const handleManualRefetch = async () => {
    setRefreshing(true);
    try {
      await refetch();
      notify.success("Datos sincronizados con el servidor.");
    } catch {
      notify.error("No fue posible actualizar los datos.");
    } finally {
      setRefreshing(false);
    }
  };

  if (isLoading) {
    return (
      <MainLayout>
        <ComparisonDetailSkeleton />
      </MainLayout>
    );
  }

  if (isError || !comparison) {
    return (
      <MainLayout>
        <div className="flex flex-col items-center justify-center p-8 min-h-[400px] border border-border/60 rounded-xl bg-card text-center select-none max-w-xl mx-auto my-12 animate-in fade-in duration-300 shadow-2xs">
          <AlertTriangle className="h-10 w-10 text-destructive mb-4" />
          <h3 className="text-h3 font-bold text-foreground mb-1">
            {MESSAGES.errors.common.title}
          </h3>
          <p className="text-body-sm text-muted-foreground max-w-sm mx-auto mb-5">
            {MESSAGES.errors.comparison.fetch_detail}
          </p>
          <div className="flex gap-3">
            <button 
              onClick={() => router.push(ROUTES.COMPARISONS.LIST)}
              className="px-4 py-2 border border-border hover:bg-muted text-foreground font-bold rounded-lg text-body-sm transition-colors cursor-pointer"
            >
              Regresar al listado
            </button>
            <button 
              onClick={() => refetch()}
              className="px-4 py-2 bg-primary hover:bg-primary/90 text-primary-foreground font-bold rounded-lg text-body-sm flex items-center gap-1.5 transition-colors cursor-pointer"
            >
              <RefreshCw className="h-4 w-4" />
              {MESSAGES.common.retry}
            </button>
          </div>
        </div>
      </MainLayout>
    );
  }

  const providerName = getProviderLabel(comparison.provider);

  // Analizar archivos cargados
  const filesMap = new Map(comparison.uploaded_files?.map((f: any) => [f.file_type, f]) || []);
  const hasPrev = filesMap.has("PREFACTURA_PREV");
  const hasCurr = filesMap.has("PREFACTURA_CURR");
  const hasBackup = filesMap.has("BACKUP_JD");
  const hasAllFiles = hasPrev && hasCurr && hasBackup;

  const handleRunReconciliation = async () => {
    if (
      !hasAllFiles ||
      comparison.status === ComparisonStatus.COMPLETADA ||
      comparison.status === ComparisonStatus.PROCESANDO
    ) {
      return;
    }
    setCalculating(true);
    try {
      await ComparisonService.calculate(comparison.id);
      setConfirmCalculateOpen(false);
      notify.success("Conciliación ejecutada y cerrada exitosamente.");
      refetch();
    } catch (err: any) {
      const detail = err?.detail ?? err?.data?.detail;
      let msg = "No fue posible ejecutar el cálculo por bloqueo del ciclo de vida.";
      if (typeof detail === "string") {
        msg = detail;
      } else if (detail && typeof detail === "object" && typeof detail.message === "string") {
        msg = detail.message;
      } else if (typeof err?.message === "string" && err.message.trim()) {
        msg = err.message;
      }
      notify.error(msg);
      if (err?.status === 409) {
        setConfirmCalculateOpen(false);
        refetch();
      }
    } finally {
      setCalculating(false);
    }
  };

  // Calcular porcentaje de preparación
  let prepPercent = 0;
  if (hasPrev) prepPercent += 33;
  if (hasCurr) prepPercent += 33;
  if (hasBackup) prepPercent += 34;

  return (
    <MainLayout>
      <div className="space-y-6 max-w-7xl mx-auto animate-in fade-in duration-300 text-body">
        {/* Encabezado Corporativo */}
        <ComparisonDetailHeader
          comparison={comparison}
          onRefresh={() => setConfirmCalculateOpen(true)}
          isRefreshing={calculating}
          onRefetch={handleManualRefetch}
          isRefetching={refreshing || isRefetching}
        />

        {/* Nivel 2: Resumen del Proceso (Timeline Compacto) */}
        <ComparisonDetailTimeline comparison={comparison} />

        {/* Layout Principal Grid (Audit Content + Gestor Documental) */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Main Content Column */}
          <div className="xl:col-span-8 2xl:col-span-9 min-w-0 space-y-6">
            {comparison.status === ComparisonStatus.COMPLETADA ? (
              <>
                {/* Nivel 1: Resumen Ejecutivo */}
                <ComparisonDetailExecutiveSummary comparison={comparison} />

                {/* Nivel 2.5: Snapshot de Cálculo y Trazabilidad Forense (Fase 5) */}
                <ComparisonCalculationSnapshot comparison={comparison} />

                {/* Nivel 3 & 4: Detalle por Categoría de Infraestructura */}
                <div className="space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-border/40 pb-2.5">
                    <div>
                      <h3 className="text-body font-black tracking-tight text-foreground uppercase">
                        Detalle por Categoría de Infraestructura
                      </h3>
                      <p className="text-caption text-muted-foreground">
                        {resultsKeys.length} servicios auditados con soporte y evidencias operativas
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <div className="inline-flex rounded-lg border border-border/50 bg-muted/30 p-0.5 text-caption font-semibold">
                        <button
                          type="button"
                          onClick={() => setServiceStatusFilter("ALL")}
                          className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
                            serviceStatusFilter === "ALL"
                              ? "bg-background text-foreground shadow-2xs"
                              : "text-muted-foreground hover:text-foreground"
                          }`}
                        >
                          Todos ({resultsKeys.length})
                        </button>
                        <button
                          type="button"
                          onClick={() => setServiceStatusFilter("FAIL")}
                          className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
                            serviceStatusFilter === "FAIL"
                              ? "bg-rose-500/15 text-rose-700 dark:text-rose-300 shadow-2xs"
                              : "text-muted-foreground hover:text-foreground"
                          }`}
                        >
                          FAIL ({failServiceCount})
                        </button>
                        <button
                          type="button"
                          onClick={() => setServiceStatusFilter("PASS")}
                          className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
                            serviceStatusFilter === "PASS"
                              ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 shadow-2xs"
                              : "text-muted-foreground hover:text-foreground"
                          }`}
                        >
                          PASS ({passServiceCount})
                        </button>
                      </div>

                      <button
                        onClick={() => setShowAuditRulesMode(!showAuditRulesMode)}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-caption font-bold transition-all border cursor-pointer select-none ${
                          showAuditRulesMode
                            ? "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30 shadow-2xs"
                            : "bg-muted/40 hover:bg-muted text-muted-foreground border-border/40"
                        }`}
                        title="Habilitar Modo Auditoría Técnica (Reglas comerciales en segundo plano)"
                      >
                        <Shield className="h-3.5 w-3.5" />
                        <span>{showAuditRulesMode ? "Modo Auditoría Activo" : "Modo Auditoría (Técnico)"}</span>
                      </button>
                    </div>
                  </div>

                  {/* Lista de Tarjetas de Servicio (Nivel 3 & 4) */}
                  <div className="space-y-3">
                    {filteredResultsKeys.length === 0 ? (
                      <div className="p-6 rounded-xl border border-border/60 bg-muted/20 text-center text-body-sm text-muted-foreground">
                        No hay servicios con el filtro seleccionado ({serviceStatusFilter}).
                      </div>
                    ) : (
                      filteredResultsKeys.map((infra) => {
                        const val = comparison.results?.[infra];
                        return (
                          <ComparisonServiceCard
                            key={infra}
                            infra={infra}
                            val={val}
                            monthPrevious={comparison.month_previous}
                            monthCurrent={comparison.month_current}
                            showAuditRulesMode={showAuditRulesMode}
                          />
                        );
                      })
                    )}
                  </div>
                </div>
              </>
            ) : (
              /* Centro de Preparación (Estado No Completado) */
              <div className="space-y-6">
                <EnterpriseCard
                  title="Diagnóstico de Preparación de Auditoría"
                  subtitle="Evaluación previa a la ejecución del motor matemático"
                >
                  <div className="space-y-5">
                    <div className="space-y-2">
                      <div className="flex justify-between text-body font-bold text-foreground">
                        <span>Estado de Preparación</span>
                        <span className="font-mono text-primary font-black text-h3">{prepPercent}%</span>
                      </div>
                      <div className="h-2 w-full bg-muted rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-300 ${
                            prepPercent === 100 
                              ? "bg-emerald-500" 
                              : "bg-blue-500 animate-pulse"
                          }`}
                          style={{ width: `${prepPercent}%` }}
                        />
                      </div>
                    </div>

                    <div className="space-y-3 pt-2">
                      <h4 className="text-caption font-bold text-muted-foreground uppercase tracking-wider">Validaciones Previas</h4>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-body-sm">
                        <div className="flex items-center gap-2 p-2.5 bg-muted/10 border border-border/40 rounded-lg">
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          <span className="text-foreground/80 font-semibold">Registro inicializado</span>
                        </div>
                        <div className="flex items-center gap-2 p-2.5 bg-muted/10 border border-border/40 rounded-lg">
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          <span className="text-foreground/80 font-semibold">Proveedor validado ({providerName})</span>
                        </div>
                        <div className="flex items-center gap-2 p-2.5 bg-muted/10 border border-border/40 rounded-lg">
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          <span className="text-foreground/80 font-semibold">Rango de período correcto</span>
                        </div>
                        <div className={`flex items-center gap-2 p-2.5 border rounded-lg ${hasPrev ? "bg-muted/10 border-border/40" : "bg-amber-500/[0.02] border-amber-500/10"}`}>
                          {hasPrev ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          ) : (
                            <Clock className="h-4 w-4 text-amber-500 shrink-0 animate-pulse" />
                          )}
                          <span className={hasPrev ? "text-foreground/80 font-semibold" : "text-amber-700 font-bold"}>
                            Prefactura mes anterior {hasPrev ? "cargada" : "pendiente"}
                          </span>
                        </div>
                        <div className={`flex items-center gap-2 p-2.5 border rounded-lg ${hasCurr ? "bg-muted/10 border-border/40" : "bg-amber-500/[0.02] border-amber-500/10"}`}>
                          {hasCurr ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          ) : (
                            <Clock className="h-4 w-4 text-amber-500 shrink-0 animate-pulse" />
                          )}
                          <span className={hasCurr ? "text-foreground/80 font-semibold" : "text-amber-700 font-bold"}>
                            Prefactura mes actual {hasCurr ? "cargada" : "pendiente"}
                          </span>
                        </div>
                        <div className={`flex items-center gap-2 p-2.5 border rounded-lg ${hasBackup ? "bg-muted/10 border-border/40" : "bg-amber-500/[0.02] border-amber-500/10"}`}>
                          {hasBackup ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          ) : (
                            <Clock className="h-4 w-4 text-amber-500 shrink-0 animate-pulse" />
                          )}
                          <span className={hasBackup ? "text-foreground/80 font-semibold" : "text-amber-700 font-bold"}>
                            Backup JD de novedades {hasBackup ? "cargado" : "pendiente"}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                </EnterpriseCard>

                {hasAllFiles ? (
                  <EnterpriseAlert
                    type="success"
                    title="Archivos Completos y Consistentes"
                    description="El diagnóstico de preparación se ha completado al 100%. Puede iniciar el motor matemático de conciliación desde el botón superior en la cabecera."
                  />
                ) : (
                  <EnterpriseAlert
                    type="warning"
                    title="Carga de Archivos Pendiente"
                    description="Suba los archivos de prefacturas y backup JD requeridos en el gestor documental a la derecha para habilitar la conciliación."
                  />
                )}
              </div>
            )}
          </div>

          {/* Sidebar Column */}
          <div className="xl:col-span-4 2xl:col-span-3 min-w-0 space-y-6">
            {/* Gestor Documental */}
            <ComparisonDetailFiles comparison={comparison} onUploadSuccess={refetch} />
          </div>
        </div>
        {/* Modal de Confirmación de Ejecución */}
        <Dialog open={confirmCalculateOpen} onOpenChange={(open) => !calculating && setConfirmCalculateOpen(open)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Lock className="h-4 w-4 text-emerald-600" />
                Confirmar Ejecución y Cierre de Auditoría
              </DialogTitle>
              <DialogDescription>
                Al ejecutar el motor matemático, esta conciliación quedará registrada como histórico inmutable una vez completada.
              </DialogDescription>
            </DialogHeader>
            <div className="rounded-lg border border-border/60 bg-muted/30 p-3.5 text-body-sm space-y-1.5">
              <p><span className="text-muted-foreground">Auditoría:</span> <span className="font-bold text-foreground">{comparison.name}</span></p>
              <p><span className="text-muted-foreground">Proveedor:</span> <span className="font-bold text-foreground">{providerName}</span></p>
              <p><span className="text-muted-foreground">Período:</span> <span className="font-bold text-foreground">{formatPeriodRange(comparison.month_previous, comparison.month_current)}</span></p>
              <p><span className="text-muted-foreground">Soportes cargados:</span> <span className="font-bold text-emerald-600">3 de 3 documentos</span></p>
            </div>
            <DialogFooter className="gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setConfirmCalculateOpen(false)}
                disabled={calculating}
              >
                Cancelar
              </Button>
              <Button
                type="button"
                onClick={handleRunReconciliation}
                disabled={calculating}
                className="bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5"
              >
                {calculating ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Play className="h-4 w-4 fill-current" />
                )}
                Confirmar y Ejecutar
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </MainLayout>
  );
}
