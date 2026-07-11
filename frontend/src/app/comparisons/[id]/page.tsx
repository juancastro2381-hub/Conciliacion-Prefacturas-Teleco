"use client";

import { use, useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  RefreshCw,
  BarChart2,
  CheckCircle2,
  Database,
  Play,
  FileSpreadsheet,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { MainLayout } from "@/components/layout/MainLayout";
import { useComparison } from "@/lib/hooks/useComparisons";
import { ComparisonDetailHeader } from "@/components/comparison/detail/ComparisonDetailHeader";
import { ComparisonDetailTimeline } from "@/components/comparison/detail/ComparisonDetailTimeline";
import { ComparisonDetailFiles } from "@/components/comparison/detail/ComparisonDetailFiles";
import { ComparisonDetailSkeleton } from "@/components/comparison/detail/ComparisonDetailSkeleton";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ComparisonStatus, PROVIDER_LABELS } from "@/types/comparison";
import { MESSAGES } from "@/lib/constants/messages";
import { ROUTES } from "@/lib/constants/routes";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";

interface PageProps {
  params: Promise<{ id: string }>;
}

const getMonthName = (dateStr?: string) => {
  if (!dateStr) return "";
  const date = new Date(dateStr + "T12:00:00");
  return date.toLocaleDateString("es-ES", { month: "long" }).replace(/^\w/, (c) => c.toUpperCase());
};

export default function ComparisonDetailPage({ params }: PageProps) {
  const router = useRouter();
  const { id } = use(params);

  // Fetch comparison details
  const { data: comparison, isLoading, isError, refetch, isRefetching } = useComparison(id);
  const [calculating, setCalculating] = useState(false);
  const [expandedInfra, setExpandedInfra] = useState<string | null>(null);

  // Polling automático mientras está PROCESANDO
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (comparison?.status === ComparisonStatus.PROCESANDO) {
      interval = setInterval(() => {
        refetch();
      }, 2500);
    }
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [comparison?.status, refetch]);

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
        <div className="flex flex-col items-center justify-center p-8 min-h-[400px] border border-border/60 rounded-lg bg-card text-center select-none max-w-xl mx-auto my-12 animate-in fade-in duration-300">
          <AlertTriangle className="h-10 w-10 text-destructive mb-4" />
          <h3 className="text-lg font-semibold text-foreground mb-1">
            {MESSAGES.errors.common.title}
          </h3>
          <p className="text-sm text-muted-foreground max-w-sm mx-auto mb-5">
            {MESSAGES.errors.comparison.fetch_detail}
          </p>
          <div className="flex gap-3">
            <Button variant="outline" onClick={() => router.push(ROUTES.COMPARISONS.LIST)}>
              Regresar al listado
            </Button>
            <Button onClick={() => refetch()} className="gap-2">
              <RefreshCw className="h-4 w-4" />
              {MESSAGES.common.retry}
            </Button>
          </div>
        </div>
      </MainLayout>
    );
  }

  const providerName = PROVIDER_LABELS[comparison.provider] ?? comparison.provider;

  // Analizar archivos cargados
  const filesMap = new Map(comparison.uploaded_files?.map((f) => [f.file_type, f]) || []);
  const hasAllFiles =
    filesMap.has("PREFACTURA_PREV") &&
    filesMap.has("PREFACTURA_CURR") &&
    filesMap.has("BACKUP_JD");

  const handleRunReconciliation = async () => {
    if (!hasAllFiles) return;
    setCalculating(true);
    try {
      await ComparisonService.calculate(comparison.id);
      notify.success("El motor matemático de conciliación ha iniciado.");
      refetch();
    } catch (err: any) {
      console.error(err);
      notify.error(err.detail || "Falla al ejecutar el cálculo.");
    } finally {
      setCalculating(false);
    }
  };

  const toggleExpand = (infra: string) => {
    setExpandedInfra(expandedInfra === infra ? null : infra);
  };

  const formatCurrency = (val?: number | null) => {
    if (val === undefined || val === null) return "$0.00";
    return new Intl.NumberFormat("es-CO", {
      style: "currency",
      currency: "COP",
      minimumFractionDigits: 2,
    }).format(val);
  };

  // Métricas generales calculadas del JSON (excluir la clave _trace interna)
  const resultsKeys = Object.keys(comparison.results || {}).filter((k) => k !== "_trace");
  const passedCount = resultsKeys.filter(
    (k) => (comparison.results as any)[k]?.status === "PASS"
  ).length;
  const failedCount = resultsKeys.length - passedCount;

  return (
    <MainLayout>
      <div className="space-y-6 max-w-6xl mx-auto">
        {/* Header Section */}
        <ComparisonDetailHeader
          comparison={comparison}
          onRefresh={handleRunReconciliation}
          isRefreshing={calculating || isRefetching}
        />

        {/* Content Layout Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 animate-in fade-in slide-in-from-bottom-3 duration-300">
          {/* Main Content Column */}
          <div className="lg:col-span-2 space-y-6">
            {/* Timeline Progress */}
            <ComparisonDetailTimeline
              status={comparison.status}
              createdAt={comparison.created_at}
              completedAt={comparison.completed_at}
              executionTime={comparison.execution_time_seconds}
            />

            {/* Results Preview Card */}
            <Card className="border border-border/50 shadow-xs select-none">
              <CardHeader className="pb-3 flex flex-row items-center justify-between">
                <CardTitle className="text-base font-semibold">Resumen de Resultados</CardTitle>
                {comparison.status === ComparisonStatus.COMPLETADA && (
                  <Badge
                    variant="outline"
                    className={
                      failedCount === 0
                        ? "bg-emerald-500/10 text-emerald-600 border-emerald-200"
                        : "bg-destructive/10 text-destructive border-destructive/20"
                    }
                  >
                    {failedCount === 0 ? "CONCILIADO OK" : "CON DISCREPANCIAS"}
                  </Badge>
                )}
              </CardHeader>
              <CardContent>
                {comparison.status === ComparisonStatus.COMPLETADA ? (
                  <div className="space-y-6">
                    {/* Discrepancy KPI Metrics */}
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                      <div className="p-4 border border-border/60 rounded-xl bg-muted/5">
                        <p className="text-xs font-semibold text-muted-foreground uppercase">
                          Estado del Motor
                        </p>
                        <p
                          className={`text-2xl font-bold mt-1 ${
                            failedCount === 0 ? "text-emerald-500" : "text-destructive"
                          }`}
                        >
                          {failedCount === 0 ? "PASS" : "FAIL"}
                        </p>
                        <p className="text-[10px] text-muted-foreground/80 mt-0.5">
                          {failedCount === 0
                            ? "Deltas justificados al 100%"
                            : `${failedCount} infraestructuras con fallas`}
                        </p>
                      </div>

                      <div className="p-4 border border-border/60 rounded-xl bg-muted/5">
                        <p className="text-xs font-semibold text-muted-foreground uppercase">
                          Líneas Auditadas
                        </p>
                        <p className="text-2xl font-bold text-foreground mt-1">
                          {resultsKeys.length}
                        </p>
                        <p className="text-[10px] text-muted-foreground/80 mt-0.5">
                          Categorías de infraestructura
                        </p>
                      </div>

                      <div className="p-4 border border-border/60 rounded-xl bg-muted/5">
                        <p className="text-xs font-semibold text-muted-foreground uppercase">
                          Validaciones OK
                        </p>
                        <p className="text-2xl font-bold text-emerald-600 mt-1">
                          {passedCount} / {resultsKeys.length}
                        </p>
                        <p className="text-[10px] text-muted-foreground/80 mt-0.5">
                          Coincidencia exacta con prefactura
                        </p>
                      </div>
                    </div>

                    {/* Desglose de resultados por infraestructura */}
                    <div className="space-y-4">
                      <h4 className="text-sm font-bold text-foreground">
                        Detalle por Categoría de Infraestructura
                      </h4>
                      {resultsKeys.map((infra) => {
                        const val = comparison.results?.[infra];
                        const isExpanded = expandedInfra === infra;

                        return (
                          <div
                            key={infra}
                            className="border border-border/60 rounded-xl overflow-hidden bg-card"
                          >
                            <button
                              onClick={() => toggleExpand(infra)}
                              className="w-full flex items-center justify-between p-4 hover:bg-muted/10 transition-colors text-left"
                            >
                              <div className="flex items-center gap-3">
                                <Badge
                                  className={
                                    val.status === "PASS"
                                      ? "bg-emerald-500/10 text-emerald-600 hover:bg-emerald-500/10 border-emerald-200"
                                      : "bg-destructive/10 text-destructive hover:bg-destructive/10 border-destructive/20"
                                  }
                                >
                                  {val.status}
                                </Badge>
                                <span className="font-semibold text-foreground text-sm">
                                  {infra}
                                </span>
                              </div>
                              {isExpanded ? (
                                <ChevronUp className="h-4 w-4 text-muted-foreground" />
                              ) : (
                                <ChevronDown className="h-4 w-4 text-muted-foreground" />
                              )}
                            </button>

                            {isExpanded && (
                              <div className="p-4 border-t border-border/40 bg-muted/[0.01] space-y-4 text-xs">
                                {/* Ficha técnica de la infraestructura */}
                                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pb-3 border-b border-border/40 text-muted-foreground">
                                  <div>
                                    <p className="font-semibold text-[10px] uppercase">
                                      Contraprestación Base
                                    </p>
                                    <p className="text-foreground font-mono font-medium mt-0.5">
                                      {formatCurrency(val.contraprestacion)}
                                    </p>
                                  </div>
                                  <div>
                                    <p className="font-semibold text-[10px] uppercase">
                                      Tarifa Diaria (55%)
                                    </p>
                                    <p className="text-foreground font-mono font-medium mt-0.5">
                                      {formatCurrency(val.r55)}
                                    </p>
                                  </div>
                                  <div>
                                    <p className="font-semibold text-[10px] uppercase">
                                      Delta Real Prefactura
                                    </p>
                                    <p className="text-foreground font-mono font-medium mt-0.5">
                                      {formatCurrency(val.diferencia)}
                                    </p>
                                  </div>
                                  <div>
                                    <p className="font-semibold text-[10px] uppercase">
                                      Delta Calculado Motor
                                    </p>
                                    <p className="text-foreground font-mono font-medium mt-0.5">
                                      {formatCurrency(val.resultado_final)}
                                    </p>
                                  </div>
                                </div>

                                 {/* Novedades Marzo */}
                                 <div className="space-y-2">
                                   <p className="font-bold text-foreground">
                                     Novedades {getMonthName(comparison.month_previous)} (Mes Anterior)
                                   </p>
                                   {val.marzo?.activaciones.length === 0 &&
                                   val.marzo?.cancelaciones.length === 0 ? (
                                     <p className="text-muted-foreground italic">
                                       No se registraron novedades en {getMonthName(comparison.month_previous)} para este servicio.
                                     </p>
                                  ) : (
                                    <div className="border border-border/40 rounded-lg overflow-hidden">
                                      <table className="w-full text-left font-mono">
                                        <thead className="bg-muted/10 text-[10px] uppercase text-muted-foreground border-b border-border/40">
                                          <tr>
                                            <th className="p-2">Marquilla</th>
                                            <th className="p-2">Novedad</th>
                                            <th className="p-2">Días</th>
                                            <th className="p-2 text-right">Valor COP (55%)</th>
                                          </tr>
                                        </thead>
                                        <tbody className="divide-y divide-border/40">
                                          {val.marzo?.activaciones.map((act: any, idx: number) => (
                                            <tr key={`mar-act-${idx}`} className="hover:bg-muted/5">
                                              <td className="p-2 text-foreground font-medium">
                                                {act.marquilla}
                                              </td>
                                              <td className="p-2 text-emerald-500">Activación</td>
                                              <td className="p-2">{act.dia}</td>
                                              <td className="p-2 text-right text-foreground font-semibold">
                                                {formatCurrency(act.valor)}
                                              </td>
                                            </tr>
                                          ))}
                                          {val.marzo?.cancelaciones.map((canc: any, idx: number) => (
                                            <tr key={`mar-canc-${idx}`} className="hover:bg-muted/5">
                                              <td className="p-2 text-foreground font-medium">
                                                {canc.marquilla}
                                              </td>
                                              <td className="p-2 text-destructive">Cancelación</td>
                                              <td className="p-2">{canc.dia}</td>
                                              <td className="p-2 text-right text-foreground font-semibold">
                                                {formatCurrency(canc.valor)}
                                              </td>
                                            </tr>
                                          ))}
                                        </tbody>
                                      </table>
                                    </div>
                                  )}
                                </div>

                                 {/* Novedades Abril */}
                                 <div className="space-y-2">
                                   <p className="font-bold text-foreground">
                                     Novedades {getMonthName(comparison.month_current)} (Mes Actual)
                                   </p>
                                   {val.abril?.activaciones.length === 0 &&
                                   val.abril?.cancelaciones.length === 0 ? (
                                     <p className="text-muted-foreground italic">
                                       No se registraron novedades en {getMonthName(comparison.month_current)} para este servicio.
                                     </p>
                                  ) : (
                                    <div className="border border-border/40 rounded-lg overflow-hidden">
                                      <table className="w-full text-left font-mono">
                                        <thead className="bg-muted/10 text-[10px] uppercase text-muted-foreground border-b border-border/40">
                                          <tr>
                                            <th className="p-2">Marquilla</th>
                                            <th className="p-2">Novedad</th>
                                            <th className="p-2">Días</th>
                                            <th className="p-2 text-right">Valor COP (55%)</th>
                                          </tr>
                                        </thead>
                                        <tbody className="divide-y divide-border/40">
                                          {val.abril?.activaciones.map((act: any, idx: number) => (
                                            <tr key={`abr-act-${idx}`} className="hover:bg-muted/5">
                                              <td className="p-2 text-foreground font-medium">
                                                {act.marquilla}
                                              </td>
                                              <td className="p-2 text-emerald-500">Activación</td>
                                              <td className="p-2">{act.dias}</td>
                                              <td className="p-2 text-right text-foreground font-semibold">
                                                {formatCurrency(act.valor)}
                                              </td>
                                            </tr>
                                          ))}
                                          {val.abril?.cancelaciones.map((canc: any, idx: number) => (
                                            <tr key={`abr-canc-${idx}`} className="hover:bg-muted/5">
                                              <td className="p-2 text-foreground font-medium">
                                                {canc.marquilla}
                                              </td>
                                              <td className="p-2 text-destructive">Cancelación</td>
                                              <td className="p-2">{canc.dias_sin_facturar} (Inactivos)</td>
                                              <td className="p-2 text-right text-foreground font-semibold">
                                                {formatCurrency(canc.valor)}
                                              </td>
                                            </tr>
                                          ))}
                                        </tbody>
                                      </table>
                                    </div>
                                  )}
                                </div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ) : comparison.status === ComparisonStatus.PROCESANDO ? (
                  <div className="flex flex-col items-center justify-center py-10 text-muted-foreground text-center">
                    <RefreshCw className="h-8 w-8 text-primary animate-spin mb-3" />
                    <p className="text-sm font-semibold text-foreground">Procesando Conciliación...</p>
                    <p className="text-xs text-muted-foreground mt-1 max-w-[280px]">
                      Estamos procesando las tarifas y mapeando discrepancias contra la infraestructura. Esto puede tomar unos segundos.
                    </p>
                  </div>
                ) : comparison.status === ComparisonStatus.ERROR ? (
                  <div className="flex flex-col items-center justify-center py-10 text-muted-foreground text-center">
                    <AlertTriangle className="h-8 w-8 text-destructive mb-3" />
                    <p className="text-sm font-semibold text-foreground">El Proceso falló</p>
                    <p className="text-xs text-muted-foreground mt-1 max-w-[280px] mb-4">
                      Se encontró una falla de formato o error matemático al procesar los archivos XLSX cargados.
                    </p>
                    {hasAllFiles && (
                      <Button onClick={handleRunReconciliation} disabled={calculating} className="gap-2">
                        <RefreshCw className="h-4 w-4" />
                        Reintentar Conciliación
                      </Button>
                    )}
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center py-10 text-muted-foreground text-center">
                    {hasAllFiles ? (
                      <>
                        <CheckCircle2 className="h-10 w-10 text-emerald-500 mb-3" />
                        <p className="text-sm font-semibold text-foreground">Archivos Listos para Procesar</p>
                        <p className="text-xs text-muted-foreground mt-1 max-w-[280px] mb-5">
                          Se han cargado correctamente los archivos del mes anterior, mes actual y backup JD. Puede iniciar la comparación.
                        </p>
                        <Button
                          onClick={handleRunReconciliation}
                          disabled={calculating}
                          size="lg"
                          className="gap-2 font-semibold shadow-md bg-emerald-600 hover:bg-emerald-700 text-white border-0"
                        >
                          {calculating ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Play className="h-4 w-4 fill-white" />
                          )}
                          Ejecutar Conciliación
                        </Button>
                      </>
                    ) : (
                      <>
                        <Database className="h-8 w-8 text-muted-foreground/60 mb-3" />
                        <p className="text-sm font-semibold text-foreground">En Espera de Carga</p>
                        <p className="text-xs text-muted-foreground mt-1 max-w-[280px]">
                          Suba los archivos de prefacturas y el backup de novedades en el panel de la derecha para iniciar la comparación.
                        </p>
                      </>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Sidebar Column */}
          <div className="space-y-6">
            {/* Metadata Info Card */}
            <Card className="border border-border/50 shadow-xs select-none">
              <CardHeader className="pb-4">
                <CardTitle className="text-base font-semibold">Ficha Técnica</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div className="flex justify-between border-b border-border/40 pb-2.5">
                  <span className="text-muted-foreground font-medium">Proveedor</span>
                  <span className="text-foreground font-semibold">{providerName}</span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2.5">
                  <span className="text-muted-foreground font-medium">Mes Anterior</span>
                  <span className="text-foreground font-mono font-medium">
                    {comparison.month_previous.substring(0, 7)}
                  </span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2.5">
                  <span className="text-muted-foreground font-medium">Mes Actual</span>
                  <span className="text-foreground font-mono font-medium">
                    {comparison.month_current.substring(0, 7)}
                  </span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2.5">
                  <span className="text-muted-foreground font-medium">Versión</span>
                  <span className="text-foreground font-medium">v{comparison.version}</span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2.5">
                  <span className="text-muted-foreground font-medium">Creado</span>
                  <span className="text-foreground text-xs font-medium">
                    {new Date(comparison.created_at).toLocaleDateString("es-ES")}
                  </span>
                </div>

                <div className="flex justify-between pb-0">
                  <span className="text-muted-foreground font-medium">Última Modif.</span>
                  <span className="text-foreground text-xs font-medium">
                    {new Date(comparison.updated_at).toLocaleDateString("es-ES")}
                  </span>
                </div>
              </CardContent>
            </Card>

            {/* Uploaded Files Section */}
            <ComparisonDetailFiles comparison={comparison} onUploadSuccess={refetch} />
          </div>
        </div>
      </div>
    </MainLayout>
  );
}

// Simple loader icon fallback for Next.js layout compilation
function Loader2({ className }: { className?: string }) {
  return <RefreshCw className={`animate-spin ${className}`} />;
}
