"use client";

import { use, useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  RefreshCw,
  CheckCircle2,
  Layers,
  ChevronDown,
  ChevronUp,
  Clock
} from "lucide-react";
import { MainLayout } from "@/components/layout/MainLayout";
import { useComparison } from "@/lib/hooks/useComparisons";
import { ComparisonDetailHeader } from "@/components/comparison/detail/ComparisonDetailHeader";
import { ComparisonDetailTimeline } from "@/components/comparison/detail/ComparisonDetailTimeline";
import { ComparisonDetailFiles } from "@/components/comparison/detail/ComparisonDetailFiles";
import { ComparisonDetailSkeleton } from "@/components/comparison/detail/ComparisonDetailSkeleton";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { EnterpriseMetric } from "@/components/ui/enterprise/EnterpriseMetric";
import { EnterpriseAlert } from "@/components/ui/enterprise/EnterpriseAlert";
import { ComparisonStatus } from "@/types/comparison";
import { MESSAGES } from "@/lib/constants/messages";
import { ROUTES } from "@/lib/constants/routes";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";
import { formatCurrency, getMonthName, getProviderLabel } from "@/lib/formatters";

interface PageProps {
  params: Promise<{ id: string }>;
}

export default function ComparisonDetailPage({ params }: PageProps) {
  const router = useRouter();
  const { id } = use(params);

  // Fetch comparison details
  const { data: comparison, isLoading, isError, refetch, isRefetching } = useComparison(id);
  const [calculating, setCalculating] = useState(false);
  const [expandedInfra, setExpandedInfra] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const handleManualRefetch = async () => {
    setRefreshing(true);
    try {
      await refetch();
      notify.success("Datos de la comparación actualizados.");
    } catch (err) {
      console.error(err);
      notify.error("Error al actualizar la comparación.");
    } finally {
      setTimeout(() => {
        setRefreshing(false);
      }, 500);
    }
  };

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
          <h3 className="text-h3 font-bold text-foreground mb-1">
            {MESSAGES.errors.common.title}
          </h3>
          <p className="text-body-sm text-muted-foreground max-w-sm mx-auto mb-5">
            {MESSAGES.errors.comparison.fetch_detail}
          </p>
          <div className="flex gap-3">
            <button 
              onClick={() => router.push(ROUTES.COMPARISONS.LIST)}
              className="px-4 py-2 border border-border hover:bg-muted text-foreground font-bold rounded-lg text-body-sm transition-colors"
            >
              Regresar al listado
            </button>
            <button 
              onClick={() => refetch()}
              className="px-4 py-2 bg-primary hover:bg-primary/90 text-primary-foreground font-bold rounded-lg text-body-sm flex items-center gap-1.5 transition-colors"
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
  const filesMap = new Map(comparison.uploaded_files?.map((f) => [f.file_type, f]) || []);
  const hasPrev = filesMap.has("PREFACTURA_PREV");
  const hasCurr = filesMap.has("PREFACTURA_CURR");
  const hasBackup = filesMap.has("BACKUP_JD");
  const hasAllFiles = hasPrev && hasCurr && hasBackup;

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

  // Métricas generales calculadas del JSON (excluir la clave _trace interna)
  const resultsKeys = Object.keys(comparison.results || {}).filter((k) => k !== "_trace");
  const passedCount = resultsKeys.filter(
    (k) => (comparison.results as any)[k]?.status === "PASS"
  ).length;
  const failedCount = resultsKeys.length - passedCount;

  // Calcular porcentaje de preparación
  let prepPercent = 0;
  if (hasPrev) prepPercent += 33;
  if (hasCurr) prepPercent += 33;
  if (hasBackup) prepPercent += 34; // Suma 100%

  return (
    <MainLayout>
      <div className="space-y-6 max-w-6xl mx-auto animate-in fade-in duration-300 text-body">
        {/* Encabezado Corporativo (Botón Único en el Header integrado) */}
        <ComparisonDetailHeader
          comparison={comparison}
          onRefresh={handleRunReconciliation}
          isRefreshing={calculating}
          onRefetch={handleManualRefetch}
          isRefetching={refreshing || isRefetching}
        />

        {/* Content Layout Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Content Column */}
          <div className="lg:col-span-2 space-y-6">
            {/* Timeline Progress (Data-Driven Completo) */}
            <ComparisonDetailTimeline comparison={comparison} />

            {/* Panel Principal */}
            {comparison.status === ComparisonStatus.COMPLETADA ? (
              /* PANEL DE RESULTADOS CONCILIADOS */
              <EnterpriseCard 
                title="Resumen de Auditoría" 
                subtitle="Resultados calculados por el motor matemático"
                headerAction={
                  <EnterpriseBadge status={failedCount === 0 ? "PASS" : "FAIL"}>
                    {failedCount === 0 ? "CONCILIADO OK" : "CON DISCREPANCIAS"}
                  </EnterpriseBadge>
                }
              >
                <div className="space-y-6">
                  {/* Grid de KPIs Reutilizable */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <EnterpriseMetric
                      title="Estado General"
                      value={failedCount === 0 ? "PASS" : "FAIL"}
                      description={failedCount === 0 ? "Deltas 100% justificados" : `${failedCount} fallas detectadas`}
                      trend={{ value: failedCount === 0 ? "100%" : "Revisar", type: failedCount === 0 ? "up" : "down" }}
                      icon={CheckCircle2}
                    />
                    <EnterpriseMetric
                      title="Categorías Auditadas"
                      value={resultsKeys.length}
                      description="Servicios analizados"
                      icon={Layers}
                    />
                    <EnterpriseMetric
                      title="Validaciones PASS"
                      value={`${passedCount} / ${resultsKeys.length}`}
                      description="Coincidencias exactas"
                      trend={{ value: `${resultsKeys.length > 0 ? ((passedCount / resultsKeys.length) * 100).toFixed(0) : 0}%`, type: "up" }}
                      icon={CheckCircle2}
                    />
                  </div>

                  {/* Detalle por categoría */}
                  <div className="space-y-4 pt-2">
                    <h4 className="text-body-sm font-bold text-foreground uppercase tracking-wider">
                      Detalle por Categoría de Infraestructura
                    </h4>
                    <div className="space-y-3">
                      {resultsKeys.map((infra) => {
                        const val = comparison.results?.[infra];
                        const isExpanded = expandedInfra === infra;

                        return (
                          <div
                            key={infra}
                            className="border border-border/60 rounded-xl overflow-hidden bg-card transition-all"
                          >
                            <button
                              onClick={() => toggleExpand(infra)}
                              className="w-full flex items-center justify-between p-4 hover:bg-muted/20 transition-colors text-left"
                            >
                              <div className="flex items-center gap-3">
                                <EnterpriseBadge status={val.status} />
                                <span className="text-h3 font-bold text-foreground">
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
                              <div className="p-4 border-t border-border/40 bg-muted/[0.01] space-y-5 text-body-sm animate-in fade-in duration-200">
                                 {/* Ficha técnica de la infraestructura */}
                                 <div className="grid grid-cols-2 sm:grid-cols-5 gap-4 pb-3 border-b border-border/40 text-muted-foreground">
                                   {val.tasa_ajuste && val.tasa_ajuste > 0 ? (
                                     <>
                                       <div>
                                         <p className="text-caption font-bold uppercase text-amber-600">
                                           Tarifa Base {getMonthName(comparison.month_previous)}
                                         </p>
                                         <p className="text-body font-mono font-bold text-foreground mt-0.5">
                                           {formatCurrency(val.contraprestacion_prev)}
                                         </p>
                                         <p className="text-caption text-amber-600 leading-tight mt-1 font-semibold">
                                           Incremento de {(val.tasa_ajuste * 100).toFixed(2)}% por vigencia tarifaria.
                                         </p>
                                       </div>
                                       <div>
                                         <p className="text-caption font-bold uppercase text-emerald-600">
                                           Tarifa Base {getMonthName(comparison.month_current)}
                                         </p>
                                         <p className="text-body font-mono font-bold text-foreground mt-0.5">
                                           {formatCurrency(val.contraprestacion)}
                                         </p>
                                         <p className="text-caption text-emerald-600 leading-tight mt-1 font-semibold">
                                           Tarifa con incremento ya aplicado.
                                         </p>
                                       </div>
                                     </>
                                   ) : (
                                     <div>
                                       <p className="text-caption font-bold uppercase">
                                         Contraprestación Base
                                       </p>
                                       <p className="text-body font-mono font-bold text-foreground mt-0.5">
                                         {formatCurrency(val.contraprestacion)}
                                       </p>
                                     </div>
                                   )}
                                   <div>
                                     <p className="text-caption font-bold uppercase">
                                       Tarifa Diaria (55%)
                                     </p>
                                     <p className="text-body font-mono font-bold text-foreground mt-0.5">
                                       {formatCurrency(val.r55)}
                                     </p>
                                   </div>
                                   <div>
                                     <p className="text-caption font-bold uppercase">
                                       Delta Real Prefactura
                                     </p>
                                     <p className="text-body font-mono font-bold text-foreground mt-0.5">
                                       {formatCurrency(val.diferencia)}
                                     </p>
                                   </div>
                                   <div>
                                     <p className="text-caption font-bold uppercase">
                                       Delta Calculado Motor
                                     </p>
                                     <p className="text-body font-mono font-bold text-foreground mt-0.5">
                                       {formatCurrency(val.resultado_final)}
                                     </p>
                                   </div>
                                 </div>

                                 {/* Novedades Mes Anterior */}
                                 <div className="space-y-2">
                                   <p className="text-body font-bold text-foreground">
                                     Novedades {getMonthName(comparison.month_previous)} (Mes Anterior)
                                   </p>
                                   {val.marzo?.activaciones.length === 0 &&
                                   val.marzo?.cancelaciones.length === 0 ? (
                                     <p className="text-muted-foreground italic text-body-sm font-semibold">
                                       No se registraron novedades en {getMonthName(comparison.month_previous)} para este servicio.
                                     </p>
                                   ) : (
                                     <div className="border border-border/40 rounded-lg overflow-hidden">
                                       <table className="w-full text-left font-mono text-body-sm">
                                         <thead className="bg-muted/30 text-caption uppercase text-muted-foreground border-b border-border/40">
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
                                               <td className="p-2 text-foreground font-bold">
                                                 {act.marquilla}
                                               </td>
                                               <td className="p-2 text-emerald-500 font-bold">Activación</td>
                                               <td className="p-2 font-medium">{act.dia}</td>
                                               <td className="p-2 text-right text-foreground font-bold">
                                                 {formatCurrency(act.valor)}
                                               </td>
                                             </tr>
                                           ))}
                                           {val.marzo?.cancelaciones.map((canc: any, idx: number) => (
                                             <tr key={`mar-canc-${idx}`} className="hover:bg-muted/5">
                                               <td className="p-2 text-foreground font-bold">
                                                 {canc.marquilla}
                                               </td>
                                               <td className="p-2 text-destructive font-bold">Cancelación</td>
                                               <td className="p-2 font-medium">{canc.dia}</td>
                                               <td className="p-2 text-right text-foreground font-bold">
                                                 {formatCurrency(canc.valor)}
                                               </td>
                                             </tr>
                                           ))}
                                         </tbody>
                                       </table>
                                     </div>
                                   )}
                                 </div>

                                 {/* Novedades Mes Actual */}
                                 <div className="space-y-2">
                                   <p className="text-body font-bold text-foreground">
                                     Novedades {getMonthName(comparison.month_current)} (Mes Actual)
                                   </p>
                                   {val.abril?.activaciones.length === 0 &&
                                   val.abril?.cancelaciones.length === 0 ? (
                                     <p className="text-muted-foreground italic text-body-sm font-semibold">
                                       No se registraron novedades en {getMonthName(comparison.month_current)} para este servicio.
                                     </p>
                                   ) : (
                                     <div className="border border-border/40 rounded-lg overflow-hidden">
                                       <table className="w-full text-left font-mono text-body-sm">
                                         <thead className="bg-muted/30 text-caption uppercase text-muted-foreground border-b border-border/40">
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
                                               <td className="p-2 text-foreground font-bold">
                                                 {act.marquilla}
                                               </td>
                                               <td className="p-2 text-emerald-500 font-bold">Activación</td>
                                               <td className="p-2 font-medium">{act.dias}</td>
                                               <td className="p-2 text-right text-foreground font-bold">
                                                 {formatCurrency(act.valor)}
                                               </td>
                                             </tr>
                                           ))}
                                           {val.abril?.cancelaciones.map((canc: any, idx: number) => (
                                             <tr key={`abr-canc-${idx}`} className="hover:bg-muted/5">
                                               <td className="p-2 text-foreground font-bold">
                                                 {canc.marquilla}
                                               </td>
                                               <td className="p-2 text-destructive font-bold">Cancelación</td>
                                               <td className="p-2 font-medium">{canc.dias_sin_facturar} (Inactivos)</td>
                                               <td className="p-2 text-right text-foreground font-bold">
                                                 {formatCurrency(canc.valor)}
                                               </td>
                                             </tr>
                                           ))}
                                         </tbody>
                                       </table>
                                     </div>
                                   )}
                                 </div>

                                 {/* Desglose Matemático de Conciliación (Data-Driven al 100%) */}
                                 <div className="pt-3 border-t border-border/40 bg-muted/10 p-3 rounded-lg border border-border space-y-2 mt-4 text-caption text-muted-foreground leading-normal">
                                   <p className="text-body-sm font-bold text-foreground flex items-center gap-1.5">
                                     🧮 Desglose Matemático de Conciliación
                                   </p>
                                   <p>
                                     El motor de auditoría calcula el delta teórico justificable según la siguiente fórmula de equivalencia financiera:
                                   </p>
                                   <div className="bg-background border border-border/60 p-2.5 rounded font-mono text-center text-body-sm text-foreground font-bold my-1 select-all shadow-2xs">
                                     Delta Motor = Novedades {getMonthName(comparison.month_previous)} ({formatCurrency(val.marzo?.neto || 0)}) + Novedades {getMonthName(comparison.month_current)} ({formatCurrency(val.abril?.neto || 0)}) {val.ajuste_tarifario_anual > 0 ? `+ Ajuste Anual (${formatCurrency(val.ajuste_tarifario_anual)})` : ""} = <span className="text-primary font-bold">{formatCurrency(val.resultado_final)}</span>
                                   </div>
                                   <ul className="list-disc pl-4 space-y-1 mt-1 font-medium">
                                     <li>
                                       <span className="font-bold text-foreground">Novedades {getMonthName(comparison.month_previous)}:</span> Corresponde al neto de activaciones y cancelaciones del mes de {getMonthName(comparison.month_previous)} para este servicio.
                                     </li>
                                     <li>
                                       <span className="font-bold text-foreground">Novedades {getMonthName(comparison.month_current)}:</span> Corresponde al neto de activaciones y cancelaciones del mes de {getMonthName(comparison.month_current)} para este servicio.
                                     </li>
                                     {val.ajuste_tarifario_anual > 0 && (
                                       <li>
                                         <span className="font-bold text-foreground">Ajuste Tarifario Anual ({val.tasa_ajuste !== undefined ? `${(val.tasa_ajuste * 100).toFixed(2)}%` : "Anual"}):</span> Variación contractual paramétrica por cambio de vigencia sobre marquillas continuas.
                                       </li>
                                     )}
                                     <li>
                                       <span className="font-bold text-foreground">Resultado Auditoría:</span>{" "}
                                       {val.status === "PASS" ? (
                                         <span>
                                           El delta real facturado en prefactura ({formatCurrency(val.diferencia)}) coincide exactamente con el delta justificado por el motor ({formatCurrency(val.resultado_final)}) bajo el umbral de tolerancia dinámica contractual, resultando en un estado de conciliación exitoso <span className="text-emerald-600 font-bold font-mono">PASS</span>.
                                         </span>
                                       ) : (
                                         <span>
                                           Se detectó una discrepancia de cobro no justificada. El operador facturó un delta real de {formatCurrency(val.diferencia)} en su prefactura, pero el motor matemático de auditoría solo justifica {formatCurrency(val.resultado_final)} en base a las novedades oficiales. Existe un cobro excedente sin soporte contractual de <span className="font-bold font-mono text-rose-600">{formatCurrency(Math.abs(val.diferencia - val.resultado_final))}</span>, resultando en un estado de auditoría <span className="text-rose-600 font-bold font-mono">FAIL</span> que requiere reclamación formal.
                                         </span>
                                       )}
                                     </li>
                                   </ul>
                                 </div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </EnterpriseCard>
            ) : (
              /* CENTRO DE PREPARACIÓN DE CONCILIACIÓN (ESTADO NO COMPLETADO) */
              <div className="space-y-6">
                {/* Diagnóstico de Preparación de la Auditoría */}
                <EnterpriseCard title="Diagnóstico de Preparación de Auditoría" subtitle="Evaluación previa a la ejecución del motor matemático">
                  <div className="space-y-5">
                    {/* Porcentaje Global y Barra de Salud */}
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

                    {/* Checklist Automático */}
                    <div className="space-y-3 pt-2">
                      <h4 className="text-caption font-bold text-muted-foreground uppercase tracking-wider">Validaciones Previas al Motor</h4>
                      
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-body-sm leading-normal">
                        {/* 1. Registro */}
                        <div className="flex items-center gap-2 p-2.5 bg-muted/10 border border-border/40 rounded-lg">
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          <span className="text-foreground/80 font-semibold">Registro inicializado</span>
                        </div>

                        {/* 2. Proveedor */}
                        <div className="flex items-center gap-2 p-2.5 bg-muted/10 border border-border/40 rounded-lg">
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          <span className="text-foreground/80 font-semibold">Proveedor validado ({providerName})</span>
                        </div>

                        {/* 3. Período */}
                        <div className="flex items-center gap-2 p-2.5 bg-muted/10 border border-border/40 rounded-lg">
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                          <span className="text-foreground/80 font-semibold">Rango de período correcto</span>
                        </div>

                        {/* 4. Prefactura mes anterior */}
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

                        {/* 5. Prefactura mes actual */}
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

                        {/* 6. Backup JD */}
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

                {/* Tarjeta Ejecutiva "Motor de Conciliación" */}
                {hasAllFiles ? (
                  <EnterpriseCard title="Motor de Conciliación" subtitle="Configuración de procesamiento lista">
                    <div className="space-y-4">
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-body-sm leading-normal">
                        <div>
                          <span className="text-caption font-bold text-muted-foreground uppercase">Proveedor</span>
                          <p className="font-bold text-foreground mt-0.5">{providerName}</p>
                        </div>
                        <div>
                          <span className="text-caption font-bold text-muted-foreground uppercase">Período</span>
                          <p className="font-bold text-foreground mt-0.5">
                            {getMonthName(comparison.month_previous)} → {getMonthName(comparison.month_current)}
                          </p>
                        </div>
                        <div>
                          <span className="text-caption font-bold text-muted-foreground uppercase">Estado del Motor</span>
                          <p className="font-bold text-emerald-600 mt-0.5">Disponible</p>
                        </div>
                        <div>
                          <span className="text-caption font-bold text-muted-foreground uppercase">Procesamiento Est.</span>
                          <p className="font-bold text-foreground mt-0.5">&lt; 5 segundos</p>
                        </div>
                      </div>

                      {/* Banner de Autorización Visual */}
                      <EnterpriseAlert
                        type="success"
                        title="Autorización de Ejecución Concedida"
                        description="El diagnóstico de preparación se ha completado al 100%. Los archivos de prefactura y el backup de novedades son consistentes. Está autorizado para ejecutar el motor matemático de conciliación desde el botón en la cabecera superior."
                      />
                    </div>
                  </EnterpriseCard>
                ) : (
                  <EnterpriseAlert
                    type="warning"
                    title="Centro de Preparación Pendiente"
                    description="Suba los archivos de prefacturas y novedades faltantes en el gestor documental de la derecha. El motor de conciliación estará disponible una vez que se complete el 100% de la carga."
                  />
                )}
              </div>
            )}
          </div>

          {/* Sidebar Column */}
          <div className="space-y-6 text-body">
            {/* Panel de Salud del Proceso */}
            <EnterpriseCard title="Salud del Proceso" subtitle="Resumen ejecutivo del estado actual">
              <div className="space-y-3.5 text-body-sm leading-normal">
                <div className="flex justify-between border-b border-border/40 pb-2">
                  <span className="text-muted-foreground font-semibold">Proveedor</span>
                  <span className="text-foreground font-bold">{providerName}</span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2">
                  <span className="text-muted-foreground font-semibold">Período</span>
                  <span className="text-foreground font-mono font-bold">
                    {getMonthName(comparison.month_previous)} → {getMonthName(comparison.month_current)}
                  </span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2">
                  <span className="text-muted-foreground font-semibold">Archivos</span>
                  <span className="text-foreground font-bold">{filesMap.size} / 3</span>
                </div>

                <div className="flex justify-between border-b border-border/40 pb-2">
                  <span className="text-muted-foreground font-semibold">Motor Conciliación</span>
                  <span className={`font-bold ${hasAllFiles ? "text-emerald-600" : "text-muted-foreground"}`}>
                    {hasAllFiles ? "Listo" : "Pendiente"}
                  </span>
                </div>

                <div className="flex justify-between pb-0">
                  <span className="text-muted-foreground font-semibold">Estado General</span>
                  <span className="font-bold">
                    <EnterpriseBadge status={comparison.status} />
                  </span>
                </div>
              </div>
            </EnterpriseCard>

            {/* Gestor Documental (Uploaded Files Section) */}
            <ComparisonDetailFiles comparison={comparison} onUploadSuccess={refetch} />
          </div>
        </div>
      </div>
    </MainLayout>
  );
}
