"use client";

import React from "react";
import {
  CheckCircle2,
  AlertTriangle,
  Layers,
  Calendar,
  FileCheck,
  TrendingUp,
  TrendingDown,
  DollarSign
} from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { formatCurrency, formatPeriodRange, getProviderLabel } from "@/lib/formatters";

interface ComparisonDetailExecutiveSummaryProps {
  comparison: Comparison;
}

export function ComparisonDetailExecutiveSummary({
  comparison,
}: ComparisonDetailExecutiveSummaryProps) {
  const results = comparison.results || {};
  const resultsKeys = Object.keys(results).filter((k) => !k.startsWith("_"));

  const passedCount = resultsKeys.filter(
    (k) => (results as any)[k]?.status === "PASS"
  ).length;
  const failedCount = resultsKeys.length - passedCount;
  const isAllPass = failedCount === 0 && resultsKeys.length > 0;

  // Calcular deltas acumulados
  let totalDeltaReal = 0;
  let totalDeltaMotor = 0;
  for (const k of resultsKeys) {
    const val = (results as any)[k];
    if (val) {
      totalDeltaReal += val.diferencia || 0;
      totalDeltaMotor += val.resultado_final || 0;
    }
  }
  const totalDiff = Math.abs(totalDeltaMotor - totalDeltaReal);

  const filesMap = new Map(comparison.uploaded_files?.map((f) => [f.file_type, f]) || []);
  const filesCount = filesMap.size;

  const providerName = getProviderLabel(comparison.provider);
  const periodRange = formatPeriodRange(comparison.month_previous, comparison.month_current);

  return (
    <EnterpriseCard
      title="Resumen Ejecutivo de Auditoría"
      subtitle={`Conciliación oficial de prefacturas y novedades (${providerName})`}
      headerAction={
        <EnterpriseBadge status={isAllPass ? "PASS" : "FAIL"}>
          {isAllPass ? "CONCILIADO OK (100%)" : `${failedCount} DISCREPANCIAS DETECTADAS`}
        </EnterpriseBadge>
      }
    >
      <div className="space-y-4">
        {/* KPI Grid (Level 1) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
          {/* KPI 1: Estado y Coincidencias */}
          <div className="min-w-0 p-3.5 rounded-xl border border-border/70 bg-card shadow-2xs space-y-1">
            <div className="flex items-center justify-between text-muted-foreground">
              <span className="text-[11px] font-bold uppercase tracking-wider">Estado General</span>
              {isAllPass ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-rose-500" />
              )}
            </div>
            <p className={`text-h3 font-black tracking-tight ${isAllPass ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"}`}>
              {isAllPass ? "PASS" : "FAIL"}
            </p>
            <p className="text-[11px] text-muted-foreground font-medium">
              {passedCount} de {resultsKeys.length} servicios conformes
            </p>
          </div>

          {/* KPI 2: Servicios Auditados */}
          <div className="min-w-0 p-3.5 rounded-xl border border-border/70 bg-card shadow-2xs space-y-1">
            <div className="flex items-center justify-between text-muted-foreground">
              <span className="text-[11px] font-bold uppercase tracking-wider">Categorías</span>
              <Layers className="h-4 w-4 text-primary" />
            </div>
            <p className="text-h3 font-black tracking-tight text-foreground">
              {resultsKeys.length}
            </p>
            <p className="text-[11px] text-muted-foreground font-medium">
              Infraestructuras analizadas
            </p>
          </div>

          {/* KPI 3: Variación Neta */}
          <div className="min-w-0 p-3.5 rounded-xl border border-border/70 bg-card shadow-2xs space-y-1">
            <div className="flex items-center justify-between text-muted-foreground">
              <span className="text-[11px] font-bold uppercase tracking-wider">Delta Neto Total</span>
              <TrendingUp className="h-4 w-4 text-primary" />
            </div>
            <p className="text-h3 font-black tracking-tight text-foreground font-mono tabular-nums whitespace-nowrap">
              {formatCurrency(totalDeltaReal)}
            </p>
            <p className="text-[11px] text-muted-foreground font-mono">
              Diff motor: {formatCurrency(totalDiff)} ({isAllPass ? "absorbida" : "pendiente"})
            </p>
          </div>

          {/* KPI 4: Período y Soporte */}
          <div className="min-w-0 p-3.5 rounded-xl border border-border/70 bg-card shadow-2xs space-y-1">
            <div className="flex items-center justify-between text-muted-foreground">
              <span className="text-[11px] font-bold uppercase tracking-wider">Período Auditado</span>
              <Calendar className="h-4 w-4 text-muted-foreground" />
            </div>
            <p className="text-body-sm font-bold text-foreground">
              {periodRange}
            </p>
            <p className="text-[11px] text-muted-foreground font-medium">
              {filesCount}/3 archivos de soporte cargados
            </p>
          </div>
        </div>
      </div>
    </EnterpriseCard>
  );
}
