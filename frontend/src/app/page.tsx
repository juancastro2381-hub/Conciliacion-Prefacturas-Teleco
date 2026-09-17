"use client";

import { useEffect, useState, useMemo } from "react";
import { useRouter } from "next/navigation";
import { 
  PlusCircle, 
  History, 
  ShieldCheck, 
  ShieldAlert, 
  DollarSign, 
  Users, 
  Server,
  ArrowRight,
  Loader2,
  Sliders,
  Calendar,
  AlertCircle,
  TrendingUp,
  TrendingDown,
  Building,
  Briefcase,
  Layers,
  FileText
} from "lucide-react";

import { cn } from "@/lib/utils";
import { apiGet } from "@/lib/api/client";
import { MainLayout } from "@/components/layout/MainLayout";
import { EnterprisePageHeader } from "@/components/ui/enterprise/EnterprisePageHeader";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterpriseMetric } from "@/components/ui/enterprise/EnterpriseMetric";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { EnterpriseDrawer } from "@/components/ui/enterprise/EnterpriseDrawer";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { formatCurrency, getMonthName, getProviderLabel } from "@/lib/formatters";

const MONTHS_LIST = [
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

export default function ControlCenterPage() {
  const router = useRouter();
  const [comparisons, setComparisons] = useState<Comparison[]>([]);
  const [loading, setLoading] = useState(true);

  // Estado del Drawer Activo
  const [activeKpi, setActiveKpi] = useState<"comparaciones" | "pass" | "fail" | "valor" | null>(null);

  // Filtros reactivos para el listado PASS
  const [passFilterProvider, setPassFilterProvider] = useState("");
  const [passFilterComparison, setPassFilterComparison] = useState("");
  const [passFilterMonth, setPassFilterMonth] = useState("");
  const [passFilterService, setPassFilterService] = useState("");

  useEffect(() => {
    async function loadData() {
      try {
        setLoading(true);
        // Consumir el listado solicitando size=100 para capturar todo el historial activo
        const data = await apiGet<{ items: Comparison[]; total: number }>("/api/v1/comparisons?size=100");
        const list = data.items || [];
        
        // Identificar cuáles están COMPLETADAS para pre-cargar sus results en paralelo
        const completed = list.filter(c => c.status === ComparisonStatus.COMPLETADA);
        
        const detailedComparisons = await Promise.all(
          completed.map(async (c) => {
            try {
              // Obtener el detalle completo que sí incluye el campo "results"
              return await apiGet<Comparison>(`/api/v1/comparisons/${c.id}`);
            } catch (err) {
              console.error(`Error al precargar detalle de comparación ${c.id}:`, err);
              return c;
            }
          })
        );

        // Mapear los resultados detallados a la lista original
        const detailedMap = new Map(detailedComparisons.map(c => [c.id, c]));
        const mergedList = list.map(c => detailedMap.get(c.id) || c);
        
        setComparisons(mergedList);
      } catch (error) {
        console.error("Error al cargar comparaciones en el dashboard:", error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  // Cálculos generales dinámicos basados en la información 100% real
  const totalCount = comparisons.length;
  const completedComparisons = useMemo(() => {
    return comparisons.filter(c => c.status === ComparisonStatus.COMPLETADA);
  }, [comparisons]);

  const totalInProcess = comparisons.filter(c => c.status === ComparisonStatus.PROCESANDO).length;
  const totalDraft = comparisons.filter(c => c.status === ComparisonStatus.BORRADOR).length;
  const totalError = comparisons.filter(c => c.status === ComparisonStatus.ERROR).length;
  
  // Mapear todos los servicios individuales (PASS/FAIL) de todas las comparaciones
  const allServices = useMemo(() => {
    const list: Array<{
      infra: string;
      provider: string;
      comparisonName: string;
      comparisonId: string;
      status: "PASS" | "FAIL";
      deltaMotor: number;
      deltaPrefactura: number;
      diferencia: number;
      fecha: string;
      monthPrev: string;
      monthCurr: string;
      contraprestacion: number;
    }> = [];

    completedComparisons.forEach((c) => {
      const results = c.results;
      if (!results) return;
      Object.keys(results).forEach((infra) => {
        if (infra.startsWith("_")) return;
        const res = results[infra];
        const deltaMotor = res.resultado_final || 0;
        const deltaPrefactura = res.diferencia || 0;
        const diferenciaVal = deltaPrefactura - deltaMotor;

        list.push({
          infra,
          provider: c.provider,
          comparisonName: c.name,
          comparisonId: c.id,
          status: res.status as "PASS" | "FAIL",
          deltaMotor,
          deltaPrefactura,
          diferencia: diferenciaVal,
          fecha: c.created_at,
          monthPrev: c.month_previous,
          monthCurr: c.month_current,
          contraprestacion: res.contraprestacion || 0,
        });
      });
    });
    return list;
  }, [completedComparisons]);

  // Contadores PASS y FAIL consolidados
  const passCount = useMemo(() => allServices.filter(s => s.status === "PASS").length, [allServices]);
  const failCount = useMemo(() => allServices.filter(s => s.status === "FAIL").length, [allServices]);

  // Valor total conciliado (suma contraprestaciones)
  const totalConciliatedValue = useMemo(() => {
    return allServices.reduce((acc, s) => acc + s.contraprestacion, 0);
  }, [allServices]);

  const uniqueProviders = useMemo(() => new Set(completedComparisons.map(c => c.provider)), [completedComparisons]);
  const uniqueServices = useMemo(() => new Set(allServices.map(s => s.infra)), [allServices]);

  // Obtener las últimas 4 actividades del historial
  const recentActivities = useMemo(() => {
    return [...comparisons]
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
      .slice(0, 4);
  }, [comparisons]);

  // Obtener las últimas 10 comparaciones
  const lastTenComparisons = useMemo(() => {
    return [...comparisons]
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
      .slice(0, 10);
  }, [comparisons]);

  // Obtener la fecha de la última ejecución
  const lastExecutionDate = useMemo(() => {
    if (comparisons.length === 0) return "N/A";
    const sorted = [...comparisons].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
    return new Date(sorted[0].created_at).toLocaleDateString("es-CO", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit"
    });
  }, [comparisons]);

  // Obtener la última comparación completada para la tarjeta contextual lateral
  const lastCompleted = useMemo(() => {
    return [...completedComparisons]
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())[0];
  }, [completedComparisons]);

  // ==========================================
  // FILTRADO REACTIVO KPI: PASS
  // ==========================================
  const filteredPassServices = useMemo(() => {
    return allServices.filter((s) => {
      if (s.status !== "PASS") return false;
      if (passFilterProvider && s.provider !== passFilterProvider) return false;
      if (passFilterComparison && s.comparisonId !== passFilterComparison) return false;
      if (passFilterService && s.infra !== passFilterService) return false;
      if (passFilterMonth) {
        const mPrev = s.monthPrev.substring(5, 7);
        const mCurr = s.monthCurr.substring(5, 7);
        if (mPrev !== passFilterMonth && mCurr !== passFilterMonth) return false;
      }
      return true;
    });
  }, [allServices, passFilterProvider, passFilterComparison, passFilterMonth, passFilterService]);

  // ==========================================
  // LOGICA KPI: FAIL
  // ==========================================
  const failServices = useMemo(() => {
    return allServices.filter(s => s.status === "FAIL");
  }, [allServices]);

  const failSummary = useMemo(() => {
    if (failServices.length === 0) {
      return { totalCount: 0, totalValue: 0, maxDiff: 0, avgDiff: 0 };
    }
    const totalCount = failServices.length;
    const totalValue = failServices.reduce((acc, s) => acc + Math.abs(s.diferencia), 0);
    const maxDiff = failServices.reduce((max, s) => Math.max(max, Math.abs(s.diferencia)), 0);
    const avgDiff = totalValue / totalCount;
    return { totalCount, totalValue, maxDiff, avgDiff };
  }, [failServices]);

  const getSeverity = (diff: number) => {
    const absDiff = Math.abs(diff);
    if (absDiff > 10000000) return { label: "Crítica", color: "text-rose-600 bg-rose-500/10 border-rose-500/20" };
    if (absDiff > 1000000) return { label: "Alta", color: "text-orange-600 bg-orange-500/10 border-orange-500/20" };
    if (absDiff > 100000) return { label: "Media", color: "text-amber-600 bg-amber-500/10 border-amber-500/20" };
    return { label: "Baja", color: "text-blue-600 bg-blue-500/10 border-blue-500/20" };
  };

  // ==========================================
  // LOGICA KPI: VALOR AUDITADO
  // ==========================================
  const financialSummary = useMemo(() => {
    let totalAuditado = 0;
    let totalPass = 0;
    let totalFail = 0;
    
    allServices.forEach((s) => {
      totalAuditado += s.contraprestacion;
      if (s.status === "PASS") {
        totalPass += s.contraprestacion;
      } else {
        totalFail += s.contraprestacion;
      }
    });

    const valorReclamable = failServices.reduce((acc, s) => acc + Math.abs(s.diferencia), 0);

    return {
      totalAuditado,
      totalPass,
      totalFail,
      valorReclamable,
      passPercent: totalAuditado > 0 ? (totalPass / totalAuditado) * 100 : 0,
      failPercent: totalAuditado > 0 ? (totalFail / totalAuditado) * 100 : 0,
    };
  }, [allServices, failServices]);

  return (
    <MainLayout>
      <div className="space-y-6 max-w-6xl mx-auto animate-in fade-in duration-300">
        {/* Encabezado Principal */}
        <EnterprisePageHeader
          title="Centro de Control de Conciliación"
          description="Monitoreo ejecutivo de prefacturas, auditoría de novedades y trazabilidad tarifaria en tiempo real."
          breadcrumbs={[{ label: "Inicio" }]}
          actions={
            <button
              onClick={() => router.push("/comparisons/new")}
              className="flex items-center gap-2 bg-primary hover:bg-primary/95 text-primary-foreground font-bold px-4 py-2.5 rounded-lg shadow-2xs transition-all hover:scale-[1.01] active:scale-[0.99] text-body-sm"
            >
              <PlusCircle className="h-4 w-4" />
              Nueva Comparación
            </button>
          }
        />

        {/* Dashboard Métricas (KPI Grid) */}
        {loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 select-none">
            {[...Array(4)].map((_, idx) => (
              <div key={idx} className="bg-card border border-border/80 rounded-xl p-5 h-28 flex flex-col justify-between animate-pulse">
                <div className="h-4 w-28 bg-muted rounded" />
                <div className="h-8 w-24 bg-muted rounded my-2" />
                <div className="h-3.5 w-32 bg-muted rounded" />
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <EnterpriseMetric
              title="Comparaciones Realizadas"
              value={totalCount}
              description="Procesos cargados en total"
              icon={History}
              interactive={true}
              onClick={() => setActiveKpi("comparaciones")}
            />
            <EnterpriseMetric
              title="Conciliaciones PASS"
              value={passCount}
              trend={{ value: `${totalCount > 0 && (passCount + failCount) > 0 ? ((passCount / (passCount + failCount)) * 100).toFixed(0) : 0}%`, type: "up" }}
              description="Servicios sin discrepancias"
              icon={ShieldCheck}
              interactive={true}
              onClick={() => setActiveKpi("pass")}
            />
            <EnterpriseMetric
              title="Discrepancias FAIL"
              value={failCount}
              trend={{ value: `${totalCount > 0 && (passCount + failCount) > 0 ? ((failCount / (passCount + failCount)) * 100).toFixed(0) : 0}%`, type: failCount > 0 ? "down" : "neutral" }}
              description="Requieren atención analítica"
              icon={ShieldAlert}
              interactive={true}
              onClick={() => setActiveKpi("fail")}
            />
            <EnterpriseMetric
              title="Valor Auditado (COP)"
              value={formatCurrency(totalConciliatedValue)}
              description="Total contraprestación base"
              icon={DollarSign}
              interactive={true}
              onClick={() => setActiveKpi("valor")}
            />
          </div>
        )}

        {/* Paneles Principales (Gráficos y Novedades) */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Columna Izquierda: Gráficos de Comportamiento */}
          <div className="lg:col-span-2 space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
              {/* Widget 1: PASS vs FAIL */}
              <EnterpriseCard title="Efectividad de Conciliación" subtitle="Porcentaje de éxito global de las prefacturas">
                {loading ? (
                  <div className="h-40 flex flex-col items-center justify-center space-y-3 animate-pulse">
                    <div className="w-20 h-20 rounded-full border-4 border-muted border-t-transparent animate-spin" />
                    <div className="h-4 w-32 bg-muted rounded" />
                  </div>
                ) : totalCount === 0 || (passCount === 0 && failCount === 0) ? (
                  <p className="text-muted-foreground text-center italic py-10 text-body-sm">Sin datos de conciliación calculados</p>
                ) : (
                  <div className="flex flex-col items-center justify-center h-40 space-y-4">
                    {/* Gráfico circular simplificado por SVG */}
                    <svg className="w-24 h-24 transform -rotate-90">
                      <circle cx="48" cy="48" r="40" className="stroke-muted fill-none" strokeWidth="8" />
                      <circle 
                        cx="48" 
                        cy="48" 
                        r="40" 
                        className="stroke-emerald-500 fill-none" 
                        strokeWidth="8" 
                        strokeDasharray="251.2" 
                        strokeDashoffset={251.2 - (251.2 * passCount) / ((passCount + failCount) || 1)} 
                      />
                    </svg>
                    <div className="flex gap-4 text-caption font-bold">
                      <div className="flex items-center gap-1.5 text-emerald-600">
                        <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                        PASS ({passCount})
                      </div>
                      <div className="flex items-center gap-1.5 text-rose-600">
                        <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
                        FAIL ({failCount})
                      </div>
                    </div>
                  </div>
                )}
              </EnterpriseCard>

              {/* Widget 2: Proveedores y Cobertura */}
              <EnterpriseCard title="Cobertura Operadores & Servicios" subtitle="Distribución de la auditoría en la infraestructura">
                {loading ? (
                  <div className="grid grid-cols-2 gap-4 py-4 animate-pulse">
                    <div className="bg-muted rounded-xl h-24" />
                    <div className="bg-muted rounded-xl h-24" />
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-4 py-4">
                    <div className="bg-primary/[0.02] border border-primary/5 rounded-xl p-4 text-center">
                      <Users className="h-5 w-5 text-primary mx-auto mb-1.5" />
                      <p className="text-h1 text-foreground leading-none">{uniqueProviders.size}</p>
                      <p className="text-caption font-bold text-muted-foreground uppercase mt-1">Operadores</p>
                    </div>
                    <div className="bg-primary/[0.02] border border-primary/5 rounded-xl p-4 text-center">
                      <Server className="h-5 w-5 text-primary mx-auto mb-1.5" />
                      <p className="text-h1 text-foreground leading-none">{uniqueServices.size}</p>
                      <p className="text-caption font-bold text-muted-foreground uppercase mt-1">Servicios</p>
                    </div>
                  </div>
                )}
              </EnterpriseCard>
            </div>

            {/* Listado de Actividad Reciente */}
            <EnterpriseCard title="Actividad de Conciliación Reciente" subtitle="Resumen de los últimos procesos de auditoría ejecutados">
              {loading ? (
                <div className="space-y-3 py-2 select-none animate-pulse">
                  {[...Array(3)].map((_, i) => (
                    <div key={i} className="h-10 bg-muted rounded-lg w-full" />
                  ))}
                </div>
              ) : recentActivities.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground italic text-body-sm">
                  No hay actividades registradas en el sistema.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-body border-collapse">
                    <thead>
                      <tr className="border-b border-border/40 text-muted-foreground font-semibold">
                        <th className="py-2.5">Proceso / Comparación</th>
                        <th className="py-2.5">Proveedor</th>
                        <th className="py-2.5">Meses Comparados</th>
                        <th className="py-2.5">Estatus</th>
                        <th className="py-2.5 text-right">Detalle</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/30">
                      {recentActivities.map((c) => (
                        <tr key={c.id} className="hover:bg-muted/10 transition-colors">
                          <td className="py-2.5 font-bold text-foreground max-w-[200px] truncate">
                            {c.name}
                          </td>
                          <td className="py-2.5 text-muted-foreground font-medium">
                            {getProviderLabel(c.provider)}
                          </td>
                          <td className="py-2.5 text-muted-foreground font-mono font-medium">
                            {getMonthName(c.month_previous)} → {getMonthName(c.month_current)}
                          </td>
                          <td className="py-2.5">
                            <EnterpriseBadge status={c.status} />
                          </td>
                          <td className="py-2.5 text-right">
                            <button
                              onClick={() => router.push(`/comparisons/${c.id}`)}
                              className="text-primary hover:text-primary/80 font-bold flex items-center justify-end gap-1 text-caption"
                            >
                              Ver
                              <ArrowRight className="h-3 w-3" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </EnterpriseCard>
          </div>

          {/* Columna Derecha: Accesos Rápidos & Configuraciones */}
          <div className="space-y-6">
            <EnterpriseCard title="Accesos Rápidos" subtitle="Operaciones comunes del analista">
              <div className="space-y-2 py-1">
                <button
                  onClick={() => router.push("/comparisons/new")}
                  className="w-full flex items-center justify-between p-3 rounded-lg border border-border/80 hover:border-primary hover:bg-primary/[0.02] text-left transition-all"
                >
                  <div className="space-y-0.5">
                    <p className="font-bold text-foreground leading-none text-body">Nueva Comparación</p>
                    <p className="text-caption text-muted-foreground leading-none">Subir prefacturas y auditar novedades</p>
                  </div>
                  <PlusCircle className="h-4 w-4 text-muted-foreground" />
                </button>
                <button
                  onClick={() => router.push("/comparisons")}
                  className="w-full flex items-center justify-between p-3 rounded-lg border border-border/80 hover:border-primary hover:bg-primary/[0.02] text-left transition-all"
                >
                  <div className="space-y-0.5">
                    <p className="font-bold text-foreground leading-none text-body">Ver Historial Completo</p>
                    <p className="text-caption text-muted-foreground leading-none">Histórico de conciliaciones procesadas</p>
                  </div>
                  <History className="h-4 w-4 text-muted-foreground" />
                </button>
                <button
                  onClick={() => router.push("/annual-tariff-configs")}
                  className="w-full flex items-center justify-between p-3 rounded-lg border border-border/80 hover:border-primary hover:bg-primary/[0.02] text-left transition-all"
                >
                  <div className="space-y-0.5">
                    <p className="font-bold text-foreground leading-none text-body">Ajustes Tarifarios</p>
                    <p className="text-caption text-muted-foreground leading-none">Digitalizar tasas de vigencia anual</p>
                  </div>
                  <Sliders className="h-4 w-4 text-muted-foreground" />
                </button>
              </div>
            </EnterpriseCard>

            {/* Widget dinámico: Resumen del Último Proceso Auditado (Data-Driven) */}
            <EnterpriseCard title="Último Proceso de Auditoría" subtitle="Resultado de conciliación más reciente">
              {loading ? (
                <div className="space-y-3 py-2 animate-pulse select-none">
                  <div className="h-4 w-full bg-muted rounded" />
                  <div className="h-4 w-3/4 bg-muted rounded" />
                  <div className="h-4 w-1/2 bg-muted rounded" />
                </div>
              ) : !lastCompleted ? (
                <div className="text-muted-foreground text-center italic py-4 text-body-sm flex flex-col items-center gap-1">
                  <AlertCircle className="h-5 w-5 text-muted-foreground" />
                  No hay procesos completados en la base de datos.
                </div>
              ) : (
                <div className="space-y-3 py-1 text-body-sm leading-normal">
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground font-medium">Nombre</span>
                    <span className="text-foreground font-bold text-right max-w-[150px] truncate" title={lastCompleted.name}>
                      {lastCompleted.name}
                    </span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground font-medium">Proveedor</span>
                    <span className="text-foreground font-bold">{getProviderLabel(lastCompleted.provider)}</span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground font-medium">Período</span>
                    <span className="text-foreground font-bold font-mono">
                      {getMonthName(lastCompleted.month_previous)} → {getMonthName(lastCompleted.month_current)}
                    </span>
                  </div>
                  <div className="flex justify-between border-b border-border/40 pb-2">
                    <span className="text-muted-foreground font-medium">Estado General</span>
                    <span>
                      <EnterpriseBadge status={lastCompleted.status} />
                    </span>
                  </div>
                  <div className="flex justify-between pt-1">
                    <button
                      onClick={() => router.push(`/comparisons/${lastCompleted.id}`)}
                      className="text-primary hover:text-primary/80 font-bold flex items-center gap-1 text-caption"
                    >
                      Ir al detalle del proceso
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              )}
            </EnterpriseCard>
          </div>
        </div>
      </div>

      {/* ======================================================== */}
      {/* 1. DRAWER COMPARACIONES REALIZADAS */}
      {/* ======================================================== */}
      <EnterpriseDrawer
        isOpen={activeKpi === "comparaciones"}
        onClose={() => setActiveKpi(null)}
        title="Historial de Comparaciones"
        subtitle="Monitoreo ejecutivo de los procesos auditados en el sistema"
      >
        <div className="space-y-6 select-none animate-in fade-in duration-200">
          {/* Métricas rápidas por estatus */}
          <div className="grid grid-cols-2 gap-3">
            <div className="bg-muted/15 border border-border/40 rounded-xl p-3">
              <span className="text-[10px] text-muted-foreground uppercase font-bold">Completadas</span>
              <p className="text-h2 font-black text-foreground">{completedComparisons.length}</p>
            </div>
            <div className="bg-muted/15 border border-border/40 rounded-xl p-3">
              <span className="text-[10px] text-muted-foreground uppercase font-bold">En Proceso</span>
              <p className="text-h2 font-black text-foreground">{totalInProcess}</p>
            </div>
            <div className="bg-muted/15 border border-border/40 rounded-xl p-3">
              <span className="text-[10px] text-muted-foreground uppercase font-bold">Borradores</span>
              <p className="text-h2 font-black text-foreground">{totalDraft}</p>
            </div>
            <div className="bg-muted/15 border border-border/40 rounded-xl p-3">
              <span className="text-[10px] text-muted-foreground uppercase font-bold">Fallidos/Error</span>
              <p className="text-h2 font-black text-foreground">{totalError}</p>
            </div>
          </div>

          {/* Última ejecución */}
          <div className="bg-primary/[0.02] border border-primary/5 p-4 rounded-xl flex items-center gap-3">
            <Calendar className="h-5 w-5 text-primary shrink-0" />
            <div>
              <p className="text-caption text-muted-foreground font-bold uppercase leading-none">Última ejecución registrada</p>
              <p className="text-body font-black text-foreground mt-1">{lastExecutionDate}</p>
            </div>
          </div>

          {/* Listado de las últimas 10 */}
          <div className="space-y-3">
            <h3 className="text-caption font-bold text-muted-foreground uppercase tracking-wider">Últimos 10 Procesos</h3>
            <div className="divide-y divide-border/40 border border-border/40 rounded-xl overflow-hidden bg-background/50">
              {lastTenComparisons.map((c) => (
                <div key={c.id} className="p-3.5 hover:bg-muted/10 transition-colors flex items-center justify-between text-body-sm">
                  <div className="space-y-1">
                    <p className="font-bold text-foreground truncate max-w-[220px]" title={c.name}>{c.name}</p>
                    <div className="flex items-center gap-2 text-caption text-muted-foreground font-medium">
                      <span>{getProviderLabel(c.provider)}</span>
                      <span>•</span>
                      <span className="font-mono">{getMonthName(c.month_previous)} → {getMonthName(c.month_current)}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <EnterpriseBadge status={c.status} />
                    <button
                      onClick={() => {
                        setActiveKpi(null);
                        router.push(`/comparisons/${c.id}`);
                      }}
                      className="p-1 hover:bg-muted text-primary rounded-md transition-colors"
                      title="Abrir Auditoría"
                    >
                      <ArrowRight className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Botón ver historial completo */}
          <button
            onClick={() => {
              setActiveKpi(null);
              router.push("/comparisons");
            }}
            className="w-full flex items-center justify-center gap-1.5 bg-primary hover:bg-primary/95 text-primary-foreground font-bold py-2.5 rounded-lg transition-all text-body-sm shadow-xs"
          >
            Ver Historial Completo
          </button>
        </div>
      </EnterpriseDrawer>

      {/* ======================================================== */}
      {/* 2. DRAWER CONCILIACIONES PASS */}
      {/* ======================================================== */}
      <EnterpriseDrawer
        isOpen={activeKpi === "pass"}
        onClose={() => setActiveKpi(null)}
        title="Conciliaciones PASS"
        subtitle="Listado de servicios auditados sin discrepancias de cobro"
      >
        <div className="space-y-5 select-none animate-in fade-in duration-200">
          
          {/* Panel de Filtros */}
          <div className="bg-muted/15 border border-border/40 p-4 rounded-xl space-y-3.5 text-body-sm font-semibold">
            <h4 className="text-caption font-bold text-muted-foreground uppercase tracking-wider leading-none">Filtros de Análisis</h4>
            
            <div className="grid grid-cols-2 gap-3 font-medium">
              {/* Proveedor */}
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground font-bold uppercase">Operador</span>
                <select
                  value={passFilterProvider}
                  onChange={(e) => setPassFilterProvider(e.target.value)}
                  className="w-full h-8 px-2 bg-background border border-border rounded-md text-caption font-bold focus:ring-1 focus:ring-ring"
                >
                  <option value="">Todos</option>
                  {Array.from(uniqueProviders).map(p => (
                    <option key={p} value={p}>{getProviderLabel(p)}</option>
                  ))}
                </select>
              </div>

              {/* Servicio */}
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground font-bold uppercase">Servicio</span>
                <select
                  value={passFilterService}
                  onChange={(e) => setPassFilterService(e.target.value)}
                  className="w-full h-8 px-2 bg-background border border-border rounded-md text-caption font-bold focus:ring-1 focus:ring-ring"
                >
                  <option value="">Todos</option>
                  {Array.from(uniqueServices).map(s => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>

              {/* Comparación */}
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground font-bold uppercase">Comparación</span>
                <select
                  value={passFilterComparison}
                  onChange={(e) => setPassFilterComparison(e.target.value)}
                  className="w-full h-8 px-2 bg-background border border-border rounded-md text-caption font-bold focus:ring-1 focus:ring-ring"
                >
                  <option value="">Todas</option>
                  {completedComparisons.map(c => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
              </div>

              {/* Mes */}
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground font-bold uppercase">Mes</span>
                <select
                  value={passFilterMonth}
                  onChange={(e) => setPassFilterMonth(e.target.value)}
                  className="w-full h-8 px-2 bg-background border border-border rounded-md text-caption font-bold focus:ring-1 focus:ring-ring"
                >
                  <option value="">Todos</option>
                  {MONTHS_LIST.map(m => (
                    <option key={m.value} value={m.value}>{m.label}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Botón limpiar */}
            {(passFilterProvider || passFilterComparison || passFilterMonth || passFilterService) && (
              <button
                onClick={() => {
                  setPassFilterProvider("");
                  setPassFilterComparison("");
                  setPassFilterMonth("");
                  setPassFilterService("");
                }}
                className="text-primary hover:text-primary/80 text-caption font-bold uppercase block text-right w-full mt-1.5"
              >
                Limpiar Filtros
              </button>
            )}
          </div>

          {/* Contador de resultados */}
          <div className="flex justify-between items-center text-caption font-bold text-muted-foreground">
            <span>Resultados Filtrados</span>
            <span className="bg-emerald-500/10 text-emerald-600 px-2 py-0.5 rounded-full border border-emerald-500/20">{filteredPassServices.length} servicios</span>
          </div>

          {/* Listado de Servicios PASS */}
          <div className="space-y-3.5 max-h-[380px] overflow-y-auto pr-1">
            {filteredPassServices.map((s, idx) => (
              <div
                key={`pass-${idx}`}
                className="bg-card border border-border/60 hover:border-emerald-500/30 hover:shadow-xs p-4 rounded-xl transition-all duration-200 relative group flex flex-col gap-3 text-body-sm"
              >
                {/* Cabecera del item */}
                <div className="flex justify-between items-start">
                  <div>
                    <h4 className="font-black text-foreground text-body-sm group-hover:text-primary transition-colors">{s.infra}</h4>
                    <p className="text-[10px] text-muted-foreground font-semibold uppercase mt-0.5">
                      {getProviderLabel(s.provider)} | {s.comparisonName}
                    </p>
                  </div>
                  <span className="text-[10px] font-black text-emerald-600 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-full font-mono uppercase">
                    PASS
                  </span>
                </div>

                {/* Grid Financiero */}
                <div className="grid grid-cols-3 gap-2 bg-muted/10 p-2.5 rounded-lg font-mono border border-border/40">
                  <div>
                    <span className="text-[9px] text-muted-foreground font-bold uppercase block">Delta Motor</span>
                    <span className="font-bold text-foreground text-caption">{formatCurrency(s.deltaMotor)}</span>
                  </div>
                  <div>
                    <span className="text-[9px] text-muted-foreground font-bold uppercase block">Delta Prefactura</span>
                    <span className="font-bold text-foreground text-caption">{formatCurrency(s.deltaPrefactura)}</span>
                  </div>
                  <div>
                    <span className="text-[9px] text-muted-foreground font-bold uppercase block">Diferencia</span>
                    <span className="font-bold text-emerald-600 text-caption">{formatCurrency(s.diferencia)}</span>
                  </div>
                </div>

                {/* Acciones */}
                <div className="flex justify-between items-center text-caption font-bold border-t border-border/40 pt-2.5 mt-0.5">
                  <span className="text-muted-foreground font-medium">Auditoría: {new Date(s.fecha).toLocaleDateString()}</span>
                  <button
                    onClick={() => {
                      setActiveKpi(null);
                      router.push(`/comparisons/${s.comparisonId}`);
                    }}
                    className="text-primary hover:text-primary/80 flex items-center gap-1 text-caption"
                  >
                    Ver Conciliación
                    <ArrowRight className="h-3 w-3" />
                  </button>
                </div>
              </div>
            ))}

            {filteredPassServices.length === 0 && (
              <div className="text-center py-10 text-muted-foreground italic text-body-sm border border-dashed border-border rounded-xl">
                No se encontraron servicios PASS con los filtros aplicados.
              </div>
            )}
          </div>
        </div>
      </EnterpriseDrawer>

      {/* ======================================================== */}
      {/* 3. DRAWER DISCREPANCIAS FAIL (La más crítica) */}
      {/* ======================================================== */}
      <EnterpriseDrawer
        isOpen={activeKpi === "fail"}
        onClose={() => setActiveKpi(null)}
        title="Discrepancias FAIL"
        subtitle="Auditoría de cobros con discrepancias detectadas por el motor"
      >
        <div className="space-y-6 select-none animate-in fade-in duration-200">
          
          {/* Header de Resumen Financiero Ejecutivo */}
          <div className="bg-rose-500/[0.02] border border-rose-500/10 p-5 rounded-2xl space-y-4">
            <div className="flex justify-between items-center">
              <span className="text-caption font-bold text-rose-600 bg-rose-500/10 border border-rose-500/20 px-2.5 py-0.5 rounded-full font-mono uppercase">
                Panel de Observaciones
              </span>
              <span className="text-caption text-muted-foreground font-bold">{failSummary.totalCount} servicios observados</span>
            </div>

            <div className="space-y-1">
              <span className="text-[10px] text-muted-foreground font-bold uppercase block">Valor Económico Comprometido</span>
              <p className="text-h1 font-black text-rose-600 leading-none">{formatCurrency(failSummary.totalValue)}</p>
            </div>

            {/* Grid de diferencias */}
            <div className="grid grid-cols-2 gap-4 pt-3 border-t border-rose-500/10 text-body-sm font-semibold">
              <div>
                <span className="text-[10px] text-muted-foreground font-bold uppercase block">Mayor Diferencia</span>
                <span className="text-foreground font-bold text-caption">{formatCurrency(failSummary.maxDiff)}</span>
              </div>
              <div>
                <span className="text-[10px] text-muted-foreground font-bold uppercase block">Promedio de Falla</span>
                <span className="text-foreground font-bold text-caption">{formatCurrency(failSummary.avgDiff)}</span>
              </div>
            </div>
          </div>

          {/* Listado de Servicios FAIL */}
          <div className="space-y-4 max-h-[380px] overflow-y-auto pr-1">
            {failServices.map((s, idx) => {
              const sev = getSeverity(s.diferencia);
              const percentage = s.deltaMotor > 0 ? ((Math.abs(s.diferencia) / s.deltaMotor) * 100).toFixed(0) : 100;
              
              return (
                <div
                  key={`fail-${idx}`}
                  className="bg-card border border-border/60 hover:border-rose-500/30 hover:shadow-xs p-4 rounded-xl transition-all duration-200 relative group flex flex-col gap-3 text-body-sm"
                >
                  {/* Cabecera del item */}
                  <div className="flex justify-between items-start">
                    <div>
                      <h4 className="font-black text-foreground text-body-sm group-hover:text-rose-600 transition-colors">{s.infra}</h4>
                      <p className="text-[10px] text-muted-foreground font-semibold uppercase mt-0.5">
                        {getProviderLabel(s.provider)} | {s.comparisonName}
                      </p>
                    </div>
                    {/* Badge de severidad */}
                    <span className={cn("text-[9px] font-black border px-2 py-0.5 rounded-full font-mono uppercase shrink-0", sev.color)}>
                      {sev.label}
                    </span>
                  </div>

                  {/* Grid Financiero */}
                  <div className="grid grid-cols-3 gap-2 bg-muted/10 p-2.5 rounded-lg font-mono border border-border/40">
                    <div>
                      <span className="text-[9px] text-muted-foreground font-bold uppercase block">Valor Motor</span>
                      <span className="font-bold text-foreground text-caption">{formatCurrency(s.deltaMotor)}</span>
                    </div>
                    <div>
                      <span className="text-[9px] text-muted-foreground font-bold uppercase block">Valor Prefactura</span>
                      <span className="font-bold text-foreground text-caption">{formatCurrency(s.deltaPrefactura)}</span>
                    </div>
                    <div>
                      <span className="text-[9px] text-muted-foreground font-bold uppercase block">Diferencia ({percentage}%)</span>
                      <span className="font-bold text-rose-600 text-caption">{formatCurrency(Math.abs(s.diferencia))}</span>
                    </div>
                  </div>

                  {/* Acciones */}
                  <div className="flex justify-between items-center text-caption font-bold border-t border-border/40 pt-2.5 mt-0.5">
                    <span className="text-muted-foreground font-medium">Período: {getMonthName(s.monthPrev)} → {getMonthName(s.monthCurr)}</span>
                    <button
                      onClick={() => {
                        setActiveKpi(null);
                        router.push(`/comparisons/${s.comparisonId}`);
                      }}
                      className="text-rose-600 hover:text-rose-700 flex items-center gap-1 text-caption bg-rose-500/5 hover:bg-rose-500/10 px-2 py-1 rounded border border-rose-500/10"
                    >
                      Abrir Conciliación
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              );
            })}

            {failServices.length === 0 && (
              <div className="text-center py-12 text-muted-foreground italic text-body-sm border border-dashed border-border rounded-xl bg-background/50">
                ¡Felicidades! No se detectaron discrepancias FAIL en la base de datos.
              </div>
            )}
          </div>
        </div>
      </EnterpriseDrawer>

      {/* ======================================================== */}
      {/* 4. DRAWER VALOR AUDITADO (Resumen Financiero) */}
      {/* ======================================================== */}
      <EnterpriseDrawer
        isOpen={activeKpi === "valor"}
        onClose={() => setActiveKpi(null)}
        title="Resumen Financiero de Auditoría"
        subtitle="Desglose y distribución monetaria del total auditado"
      >
        <div className="space-y-6 select-none animate-in fade-in duration-200">
          
          {/* Tarjeta Ejecutiva Principal */}
          <div className="bg-primary/[0.02] border border-primary/5 p-5 rounded-2xl space-y-4">
            <span className="text-[10px] text-primary font-bold bg-primary/5 border border-primary/10 px-2.5 py-0.5 rounded-full font-mono uppercase">
              Total Conciliado Global
            </span>
            <div className="space-y-1">
              <span className="text-[10px] text-muted-foreground font-bold uppercase block">Valor Total Auditado (Contraprestación Base)</span>
              <p className="text-h1 font-black text-foreground leading-none">{formatCurrency(financialSummary.totalAuditado)}</p>
            </div>
          </div>

          {/* Desglose financiero detallado */}
          <div className="bg-card border border-border/80 rounded-2xl p-4 divide-y divide-border/40 text-body-sm font-semibold">
            {/* PASS */}
            <div className="flex justify-between items-center py-3">
              <div className="space-y-0.5">
                <span className="text-foreground font-bold flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                  Valor Conciliado (PASS)
                </span>
                <span className="text-caption text-muted-foreground font-medium block">Servicios conformes con contrato</span>
              </div>
              <div className="text-right">
                <p className="text-body font-bold text-foreground">{formatCurrency(financialSummary.totalPass)}</p>
                <p className="text-caption font-bold text-emerald-600">{financialSummary.passPercent.toFixed(1)}% participación</p>
              </div>
            </div>

            {/* FAIL / Reclamable */}
            <div className="flex justify-between items-center py-3">
              <div className="space-y-0.5">
                <span className="text-foreground font-bold flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
                  Valor Observado (FAIL)
                </span>
                <span className="text-caption text-muted-foreground font-medium block">Servicios con diferencias de cobro</span>
              </div>
              <div className="text-right">
                <p className="text-body font-bold text-foreground">{formatCurrency(financialSummary.totalFail)}</p>
                <p className="text-caption font-bold text-rose-600">{financialSummary.failPercent.toFixed(1)}% participación</p>
              </div>
            </div>

            {/* Valor Reclamable */}
            <div className="flex justify-between items-center py-3 bg-rose-500/[0.01] px-2 -mx-2 rounded-lg">
              <div className="space-y-0.5">
                <span className="text-rose-600 font-bold flex items-center gap-1.5">
                  Valor Reclamable Excedente
                </span>
                <span className="text-caption text-muted-foreground font-medium block">Suma neta de las fallas de facturación</span>
              </div>
              <div className="text-right">
                <p className="text-body font-black text-rose-600">{formatCurrency(financialSummary.valorReclamable)}</p>
                <p className="text-caption text-rose-500 font-bold">100% recuperable</p>
              </div>
            </div>
          </div>

          {/* Gráfico de Distribución Porcentual */}
          <div className="space-y-3">
            <h3 className="text-caption font-bold text-muted-foreground uppercase tracking-wider">Distribución Monetaria</h3>
            <div className="h-6 w-full rounded-full bg-muted overflow-hidden flex shadow-2xs">
              {financialSummary.totalAuditado > 0 ? (
                <>
                  <div
                    className="bg-emerald-500 transition-all duration-300 flex items-center justify-center text-[9px] text-white font-black"
                    style={{ width: `${financialSummary.passPercent}%` }}
                    title={`PASS: ${financialSummary.passPercent.toFixed(1)}%`}
                  >
                    {financialSummary.passPercent > 15 ? `${financialSummary.passPercent.toFixed(0)}%` : ""}
                  </div>
                  <div
                    className="bg-rose-500 transition-all duration-300 flex items-center justify-center text-[9px] text-white font-black"
                    style={{ width: `${financialSummary.failPercent}%` }}
                    title={`FAIL: ${financialSummary.failPercent.toFixed(1)}%`}
                  >
                    {financialSummary.failPercent > 15 ? `${financialSummary.failPercent.toFixed(0)}%` : ""}
                  </div>
                </>
              ) : (
                <div className="w-full flex items-center justify-center text-[9px] text-muted-foreground font-bold">
                  Sin datos monetarios
                </div>
              )}
            </div>
            <div className="flex justify-between text-caption font-bold text-muted-foreground px-1">
              <span className="flex items-center gap-1 text-emerald-600">
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                PASS ({formatCurrency(financialSummary.totalPass)})
              </span>
              <span className="flex items-center gap-1 text-rose-600">
                <span className="w-2 h-2 rounded-full bg-rose-500" />
                FAIL ({formatCurrency(financialSummary.totalFail)})
              </span>
            </div>
          </div>
        </div>
      </EnterpriseDrawer>
    </MainLayout>
  );
}
