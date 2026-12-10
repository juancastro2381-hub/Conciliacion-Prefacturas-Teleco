"use client";

import React, { useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Shield,
  Layers,
  CheckCircle2,
  AlertCircle,
  FileSpreadsheet,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  Minus
} from "lucide-react";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { formatCurrency, getMonthName } from "@/lib/formatters";
import {
  MOVEMENT_PRESENTATION,
  formatMovementBreakdown,
  resolveRowMovementType,
  summarizeMovementCounts,
} from "@/lib/mappers/movementClassification";

interface RuleTraceProps {
  rule: any;
  formatCurrency: (v: number) => string;
}

function RuleTraceCard({ rule, formatCurrency }: RuleTraceProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const isApplied = rule.applies;

  let cleanName = rule.name;
  if (rule.rule_id === "R-001" || rule.name?.includes("Calendario")) {
    cleanName = "Calendario Comercial";
  } else if (rule.rule_id === "R-002" || rule.name?.includes("Ajuste Tarifario")) {
    cleanName = "Ajuste Tarifario Anual (IPC)";
  } else if (rule.rule_id === "R-003" || rule.name?.includes("Movimientos Duales")) {
    cleanName = "Independencia de Movimientos";
  } else if (rule.rule_id === "R-004" || rule.name?.includes("Tolerancia")) {
    cleanName = "Tolerancia por Redondeo";
  }

  const structExp = rule.metadata?.structured_explanation;
  const records = rule.metadata?.records || [];
  const totalProcesados = rule.metadata?.total_procesados;
  const totalNormalizados = rule.metadata?.total_normalizados;
  const affectedCount = totalNormalizados !== undefined ? totalNormalizados : (records.length || (isApplied ? 1 : 0));
  const hasDetails = records.length > 0;

  let executiveSummaryText = "";
  if (structExp) {
    executiveSummaryText = `${structExp.found} ${structExp.evaluated} ${structExp.decided} ${structExp.result}`;
  } else {
    const raw = rule.explanation || "";
    const bracketIdx = raw.indexOf(": [");
    if (bracketIdx !== -1) {
      executiveSummaryText = raw.slice(0, bracketIdx).trim();
      if (!executiveSummaryText.endsWith(".")) executiveSummaryText += ".";
      executiveSummaryText += " El detalle individual de cada caso puede consultarse en la tabla de evidencia.";
    } else {
      executiveSummaryText = raw.replace(/^Estado:\s*No aplica\s*\|\s*Motivo:\s*/gi, "");
    }
  }

  return (
    <div
      className={`p-3.5 rounded-lg border text-caption transition-all ${
        isApplied
          ? "bg-card border-border shadow-2xs"
          : "bg-muted/15 border-border/40 opacity-85"
      }`}
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2.5 border-b border-border/30">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="font-bold text-foreground text-body-sm">
            {cleanName}
          </span>
          <span
            className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
              isApplied
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30"
                : "bg-muted text-muted-foreground border border-border/50"
            }`}
          >
            {isApplied ? "Aplicada" : "No aplica"}
          </span>

          {totalProcesados !== undefined && (
            <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-muted/60 text-muted-foreground border border-border/40">
              Evaluadas: {totalProcesados}
            </span>
          )}

          <span
            className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold ${
              affectedCount > 0
                ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30"
                : "bg-muted text-muted-foreground border border-border/40"
            }`}
          >
            Normalizadas: {affectedCount}
          </span>
        </div>

        <div className="text-right font-mono font-bold text-body-sm shrink-0">
          <span className="text-muted-foreground text-caption font-normal mr-1.5 font-sans">
            Impacto:
          </span>
          {rule.value_impact > 0 ? (
            <span className="text-emerald-600 dark:text-emerald-400 font-bold tabular-nums">
              +{formatCurrency(rule.value_impact)}
            </span>
          ) : rule.value_impact < 0 ? (
            <span className="text-destructive font-bold tabular-nums">
              {formatCurrency(rule.value_impact)}
            </span>
          ) : (
            <span className="text-foreground font-bold tabular-nums">
              $0,00
            </span>
          )}
        </div>
      </div>

      <div className="mt-2 text-caption text-foreground/90 space-y-2">
        <p className="bg-muted/20 p-2.5 rounded border border-border/30 font-medium leading-relaxed">
          {executiveSummaryText}
        </p>

        {hasDetails && (
          <div className="flex justify-end pt-1">
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="inline-flex items-center gap-1 text-primary hover:text-primary/80 font-bold text-caption bg-primary/5 hover:bg-primary/10 px-2.5 py-1 rounded transition-colors border border-primary/20 cursor-pointer"
            >
              <span>{isExpanded ? "Ocultar evidencia" : `Ver evidencia (${records.length})`}</span>
              {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          </div>
        )}

        {isExpanded && hasDetails && (
          <div className="mt-2 border border-border/60 rounded-lg overflow-x-auto animate-in fade-in duration-150">
            <table className="w-full min-w-[480px] text-left font-mono text-[11px]">
              <thead className="bg-muted/40 text-muted-foreground border-b border-border/40">
                <tr>
                  <th className="p-2 whitespace-nowrap">Marquilla</th>
                  <th className="p-2 whitespace-nowrap">Fecha Original</th>
                  <th className="p-2 whitespace-nowrap">Día Ajustado</th>
                  <th className="p-2 whitespace-nowrap">Regla</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/30">
                {records.map((r: any, rIdx: number) => (
                  <tr key={`evid-${rIdx}`} className="hover:bg-muted/10">
                    <td className="p-2 font-bold text-foreground">{r.marquilla}</td>
                    <td className="p-2 text-muted-foreground">{r.fecha_original}</td>
                    <td className="p-2 font-semibold text-emerald-600 dark:text-emerald-400">{r.dia_ajustado}</td>
                    <td className="p-2 text-muted-foreground">{r.regla || cleanName}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

interface ComparisonServiceCardProps {
  infra: string;
  val: any;
  monthPrevious?: string;
  monthCurrent?: string;
  showAuditRulesMode: boolean;
}

export function ComparisonServiceCard({
  infra,
  val,
  monthPrevious,
  monthCurrent,
  showAuditRulesMode,
}: ComparisonServiceCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [showMovements, setShowMovements] = useState(false);

  const prevMonthName = getMonthName(monthPrevious);
  const currMonthName = getMonthName(monthCurrent);

  const actsMar = val.marzo?.activaciones || [];
  const cancsMar = val.marzo?.cancelaciones || [];
  const actsAbr = val.abril?.activaciones || [];
  const cancsAbr = val.abril?.cancelaciones || [];
  const evidenceRecords = val.movements_evidence?.records || [];

  const prevActRows = actsMar.map((row: any) => ({
    row,
    canonicalType: resolveRowMovementType(row, "PREV", "ACTIVACION", evidenceRecords),
  }));
  const prevCancRows = cancsMar.map((row: any) => ({
    row,
    canonicalType: resolveRowMovementType(row, "PREV", "CANCELACION", evidenceRecords),
  }));
  const currActRows = actsAbr.map((row: any) => ({
    row,
    canonicalType: resolveRowMovementType(row, "CURR", "ACTIVACION", evidenceRecords),
  }));
  const currCancRows = cancsAbr.map((row: any) => ({
    row,
    canonicalType: resolveRowMovementType(row, "CURR", "CANCELACION", evidenceRecords),
  }));

  const prevSummary = summarizeMovementCounts([...prevActRows, ...prevCancRows]);
  const currSummary = summarizeMovementCounts([...currActRows, ...currCancRows]);
  const allRowsSummary = summarizeMovementCounts([
    ...prevActRows,
    ...prevCancRows,
    ...currActRows,
    ...currCancRows,
  ]);

  const evidenceSummaryCounts =
    typeof val.movements_evidence?.activaciones_count === "number" &&
    typeof val.movements_evidence?.cancelaciones_count === "number" &&
    typeof val.movements_evidence?.partial_period_count === "number"
      ? {
          activaciones: val.movements_evidence.activaciones_count,
          cancelaciones: val.movements_evidence.cancelaciones_count,
          partialPeriod: val.movements_evidence.partial_period_count,
          noEvent: val.movements_evidence.no_event_count,
        }
      : allRowsSummary;

  const totalMovements =
    typeof val.movements_evidence?.total_contributing === "number"
      ? val.movements_evidence.total_contributing
      : actsMar.length + cancsMar.length + actsAbr.length + cancsAbr.length;

  // Residual oficial calculado por el backend: abs(delta_motor - diferencia_real). Sin lógica PASS/FAIL en frontend.
  const diffAbs =
    typeof val.diferencia_absoluta === "number"
      ? val.diferencia_absoluta
      : Math.abs((val.resultado_final || 0) - (val.diferencia || 0));
  const isPass = val.status === "PASS";

  return (
    <div className="border border-border/70 rounded-xl overflow-hidden bg-card transition-all shadow-2xs">
      {/* 1. Header Row (Collapsed / Top Summary) */}
      <div className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-card hover:bg-muted/10 transition-colors">
        <div className="flex items-center gap-3 flex-wrap">
          <EnterpriseBadge status={val.status} />
          <span className="text-h3 font-black tracking-tight text-foreground">
            {infra}
          </span>
          {val.cantidad_curr !== undefined && (
            <span className="inline-flex items-center gap-1.5 text-caption font-mono font-bold px-2.5 py-0.5 rounded-full bg-muted/60 text-foreground/80 border border-border/40">
              <span>{val.cantidad_curr} Marquillas</span>
              {val.diferencia_cantidad !== undefined && (
                <span
                  className={`text-[11px] px-1.5 py-0.2 rounded font-bold ${
                    val.diferencia_cantidad > 0
                      ? "text-emerald-600 dark:text-emerald-400 bg-emerald-500/10"
                      : val.diferencia_cantidad < 0
                      ? "text-rose-600 dark:text-rose-400 bg-rose-500/10"
                      : "text-muted-foreground"
                  }`}
                >
                  {val.diferencia_cantidad > 0
                    ? `(+${val.diferencia_cantidad})`
                    : val.diferencia_cantidad < 0
                    ? `(${val.diferencia_cantidad})`
                    : "(0)"}
                </span>
              )}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="inline-flex items-center gap-1.5 text-caption font-bold px-3 py-1.5 rounded-lg border border-border/60 hover:bg-muted text-foreground transition-all cursor-pointer select-none"
            aria-label={isExpanded ? "Ocultar panel del servicio" : "Ver panel del servicio"}
          >
            <span>{isExpanded ? "Ocultar resumen" : "Ver resumen"}</span>
            {isExpanded ? (
              <ChevronUp className="h-4 w-4 text-muted-foreground" />
            ) : (
              <ChevronDown className="h-4 w-4 text-muted-foreground" />
            )}
          </button>
        </div>
      </div>

      {/* 2. Service Summary Metrics Block (Level 3) */}
      {isExpanded && (
        <div className="p-4 border-t border-border/40 space-y-5 animate-in fade-in duration-200 bg-muted/[0.02]">
          {/* Top Metric Cards Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-3 pb-3 border-b border-border/40">
            {/* Metric 1: Contraprestación */}
            {val.tasa_ajuste && val.tasa_ajuste > 0 ? (
              <div className="min-w-0 p-2.5 rounded-lg bg-muted/20 border border-border/40">
                <span className="text-[11px] font-bold text-amber-600 uppercase tracking-wider block">
                  Tarifa {prevMonthName} / {currMonthName}
                </span>
                <p className="text-body-sm font-mono font-bold text-foreground mt-0.5 tabular-nums whitespace-nowrap">
                  {formatCurrency(val.contraprestacion)}
                </p>
                <span className="text-[10px] text-amber-600 font-semibold block mt-0.5">
                  IPC Anual: +{(val.tasa_ajuste * 100).toFixed(2)}%
                </span>
              </div>
            ) : (
              <div className="min-w-0 p-2.5 rounded-lg bg-muted/20 border border-border/40">
                <span className="text-[11px] font-bold text-muted-foreground uppercase tracking-wider block">
                  Contraprestación Base
                </span>
                <p className="text-body-sm font-mono font-bold text-foreground mt-0.5 tabular-nums whitespace-nowrap">
                  {formatCurrency(val.contraprestacion)}
                </p>
                <span className="text-[10px] text-muted-foreground block mt-0.5">
                  Tarifa mensual 100%
                </span>
              </div>
            )}

            {/* Metric 2: Tarifa Diaria */}
            <div className="min-w-0 p-2.5 rounded-lg bg-muted/20 border border-border/40">
              <span className="text-[11px] font-bold text-muted-foreground uppercase tracking-wider block">
                Tarifa Diaria (55%)
              </span>
              <p className="text-body-sm font-mono font-bold text-foreground mt-0.5 tabular-nums whitespace-nowrap">
                {formatCurrency(val.r55)}
              </p>
              <span className="text-[10px] text-muted-foreground block mt-0.5">
                (Base / 30) × 0.55
              </span>
            </div>

            {/* Metric 3: Cantidad¹ */}
            <div className="min-w-0 p-2.5 rounded-lg bg-muted/20 border border-border/40">
              <span className="text-[11px] font-bold text-muted-foreground uppercase tracking-wider block">
                Cantidad¹
              </span>
              <div className="mt-0.5 font-mono">
                {val.diferencia_cantidad !== undefined ? (
                  <span
                    className={`inline-block text-[11px] font-bold px-2 py-0.5 rounded ${
                      val.diferencia_cantidad > 0
                        ? "text-emerald-700 dark:text-emerald-300 bg-emerald-500/15 border border-emerald-500/30"
                        : val.diferencia_cantidad < 0
                        ? "text-rose-700 dark:text-rose-300 bg-rose-500/15 border border-rose-500/30"
                        : "text-muted-foreground bg-muted/50 border border-border/40"
                    }`}
                  >
                    {val.diferencia_cantidad > 0
                      ? `Aumentó ${val.diferencia_cantidad}`
                      : val.diferencia_cantidad < 0
                      ? `Disminuyó ${Math.abs(val.diferencia_cantidad)}`
                      : "Sin variación"}
                  </span>
                ) : (
                  <span className="text-[11px] text-muted-foreground">Sin variación</span>
                )}
              </div>
              <span className="text-[10px] text-muted-foreground block mt-1 font-mono">
                {prevMonthName}: {val.cantidad_prev ?? 0} → {currMonthName}: {val.cantidad_curr ?? 0}
              </span>
            </div>

            {/* Metric 4: Delta Real */}
            <div className="min-w-0 p-2.5 rounded-lg bg-muted/20 border border-border/40">
              <span className="text-[11px] font-bold text-muted-foreground uppercase tracking-wider block">
                Delta Real Prefactura
              </span>
              <p className="text-body-sm font-mono font-bold text-foreground mt-0.5 tabular-nums whitespace-nowrap">
                {formatCurrency(val.diferencia)}
              </p>
              <span className="text-[10px] text-muted-foreground block mt-0.5">
                Total {currMonthName} − {prevMonthName}
              </span>
            </div>

            {/* Metric 5: Delta Motor */}
            <div className="min-w-0 p-2.5 rounded-lg bg-muted/20 border border-border/40">
              <span className="text-[11px] font-bold text-muted-foreground uppercase tracking-wider block">
                Delta Motor Calculado
              </span>
              <p className="text-body-sm font-mono font-bold text-primary mt-0.5 tabular-nums whitespace-nowrap">
                {formatCurrency(val.resultado_final)}
              </p>
              <span className="text-[10px] text-muted-foreground block mt-0.5">
                Total novedades auditadas
              </span>
            </div>
          </div>

          {/* 3. Action Bar: Ver / Ocultar Detalle de Movimientos (Level 4 Progressive Disclosure) */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-caption font-bold text-foreground">
                Evidencia Operativa:
              </span>
              <span className="text-caption font-mono text-muted-foreground">
                {totalMovements} movimiento(s) contribuyente(s) ({formatMovementBreakdown(evidenceSummaryCounts)})
              </span>
              {val.movements_evidence?.total_evaluated !== undefined && (
                <span className="text-[11px] px-2 py-0.5 rounded bg-muted/60 text-muted-foreground font-mono border border-border/40">
                  Evaluados en JD: {val.movements_evidence.total_evaluated}
                </span>
              )}
              {typeof val.movements_evidence?.no_event_count === "number" && (
                <span className="text-[11px] px-2 py-0.5 rounded bg-muted/40 text-muted-foreground font-mono border border-border/40">
                  {MOVEMENT_PRESENTATION.NO_EVENT.label}: {val.movements_evidence.no_event_count}
                </span>
              )}
            </div>

            <button
              onClick={() => setShowMovements(!showMovements)}
              className="inline-flex items-center gap-1.5 text-caption font-bold px-3 py-1.5 rounded-lg bg-primary/10 hover:bg-primary/15 text-primary border border-primary/20 transition-colors cursor-pointer select-none"
            >
              <span>{showMovements ? "Ocultar tablas de movimientos" : `Ver detalle de movimientos (${totalMovements})`}</span>
              {showMovements ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          </div>

          {/* 4. Movement Evidence Tables (Progressively Disclosed) */}
          {showMovements && (
            <div className="space-y-4 pt-2 animate-in fade-in duration-200">
              {/* Novedades Mes Anterior */}
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h5 className="text-caption font-bold text-foreground uppercase tracking-wider">
                    Novedades {prevMonthName} (Mes Anterior)
                  </h5>
                  <span className="text-caption font-mono font-bold text-muted-foreground tabular-nums whitespace-nowrap">
                    Neto: {formatCurrency(val.marzo?.neto || 0)}
                  </span>
                </div>

                {actsMar.length === 0 && cancsMar.length === 0 ? (
                  <p className="text-caption text-muted-foreground italic bg-muted/15 p-2.5 rounded border border-border/30">
                    No se registraron novedades en {prevMonthName} para esta categoría.
                  </p>
                ) : (
                  <div className="border border-border/50 rounded-lg overflow-x-auto bg-card">
                    <table className="w-full text-left font-mono text-caption">
                      <thead className="bg-muted/30 text-[11px] uppercase text-muted-foreground border-b border-border/40">
                        <tr>
                          <th className="py-2 px-2 sm:px-2.5 whitespace-nowrap">Marquilla</th>
                          <th className="py-2 px-2 sm:px-2.5 whitespace-nowrap">Nombre Tenedor</th>
                          <th className="py-2 px-2 sm:px-2.5 whitespace-nowrap">Movimiento</th>
                          <th className="py-2 px-2 sm:px-2.5 text-center whitespace-nowrap">Días</th>
                          <th className="py-2 px-2 sm:px-2.5 text-right whitespace-nowrap">Valor COP (55%)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border/30">
                        {prevActRows.map(({ row: act, canonicalType }: any, idx: number) => {
                          const presentation = MOVEMENT_PRESENTATION[canonicalType as keyof typeof MOVEMENT_PRESENTATION];
                          return (
                            <tr key={`prev-act-${idx}`} className="hover:bg-muted/10">
                              <td className="py-2 px-2 sm:px-2.5 font-bold text-foreground whitespace-nowrap">
                                {act.marquilla}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-muted-foreground max-w-[130px] sm:max-w-[175px] xl:max-w-[155px] 2xl:max-w-[210px]">
                                <span className="block truncate" title={act.nombre_tenedor || "N/A"}>
                                  {act.nombre_tenedor || "N/A"}
                                </span>
                              </td>
                              <td className={`py-2 px-2 sm:px-2.5 font-bold leading-snug 2xl:whitespace-nowrap ${presentation.textClass}`}>
                                {presentation.label}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-center font-semibold text-foreground whitespace-nowrap">
                                {act.dia}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-right font-bold text-foreground tabular-nums whitespace-nowrap">
                                {formatCurrency(act.valor)}
                              </td>
                            </tr>
                          );
                        })}
                        {prevCancRows.map(({ row: canc, canonicalType }: any, idx: number) => {
                          const presentation = MOVEMENT_PRESENTATION[canonicalType as keyof typeof MOVEMENT_PRESENTATION];
                          return (
                            <tr key={`prev-canc-${idx}`} className="hover:bg-muted/10">
                              <td className="py-2 px-2 sm:px-2.5 font-bold text-foreground whitespace-nowrap">
                                {canc.marquilla}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-muted-foreground max-w-[130px] sm:max-w-[175px] xl:max-w-[155px] 2xl:max-w-[210px]">
                                <span className="block truncate" title={canc.nombre_tenedor || "N/A"}>
                                  {canc.nombre_tenedor || "N/A"}
                                </span>
                              </td>
                              <td className={`py-2 px-2 sm:px-2.5 font-bold leading-snug 2xl:whitespace-nowrap ${presentation.textClass}`}>
                                {presentation.label}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-center font-semibold text-foreground whitespace-nowrap">
                                {canc.dia}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-right font-bold text-foreground tabular-nums whitespace-nowrap">
                                {formatCurrency(canc.valor)}
                              </td>
                            </tr>
                          );
                        })}
                        <tr className="bg-muted/40 font-bold border-t border-border/50">
                          <td className="py-2 px-2 sm:px-2.5 text-foreground whitespace-nowrap" colSpan={2}>
                            TOTAL {prevMonthName.toUpperCase()}
                          </td>
                          <td className="py-2 px-2 sm:px-2.5 text-foreground" colSpan={2}>
                            {formatMovementBreakdown(prevSummary)}
                          </td>
                          <td className="py-2 px-2 sm:px-2.5 text-right text-foreground font-mono tabular-nums whitespace-nowrap">
                            {formatCurrency(val.marzo?.neto || 0)}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Novedades Mes Actual */}
              <div className="space-y-2 pt-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h5 className="text-caption font-bold text-foreground uppercase tracking-wider">
                    Novedades {currMonthName} (Mes Actual)
                  </h5>
                  <span className="text-caption font-mono font-bold text-muted-foreground tabular-nums whitespace-nowrap">
                    Neto: {formatCurrency(val.abril?.neto || 0)}
                  </span>
                </div>

                {actsAbr.length === 0 && cancsAbr.length === 0 ? (
                  <p className="text-caption text-muted-foreground italic bg-muted/15 p-2.5 rounded border border-border/30">
                    No se registraron novedades en {currMonthName} para esta categoría.
                  </p>
                ) : (
                  <div className="border border-border/50 rounded-lg overflow-x-auto bg-card">
                    <table className="w-full text-left font-mono text-caption">
                      <thead className="bg-muted/30 text-[11px] uppercase text-muted-foreground border-b border-border/40">
                        <tr>
                          <th className="py-2 px-2 sm:px-2.5 whitespace-nowrap">Marquilla</th>
                          <th className="py-2 px-2 sm:px-2.5 whitespace-nowrap">Nombre Tenedor</th>
                          <th className="py-2 px-2 sm:px-2.5 whitespace-nowrap">Movimiento</th>
                          <th className="py-2 px-2 sm:px-2.5 text-center whitespace-nowrap">Días</th>
                          <th className="py-2 px-2 sm:px-2.5 text-right whitespace-nowrap">Valor COP (55%)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border/30">
                        {currActRows.map(({ row: act, canonicalType }: any, idx: number) => {
                          const presentation = MOVEMENT_PRESENTATION[canonicalType as keyof typeof MOVEMENT_PRESENTATION];
                          return (
                            <tr key={`curr-act-${idx}`} className="hover:bg-muted/10">
                              <td className="py-2 px-2 sm:px-2.5 font-bold text-foreground whitespace-nowrap">
                                {act.marquilla}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-muted-foreground max-w-[130px] sm:max-w-[175px] xl:max-w-[155px] 2xl:max-w-[210px]">
                                <span className="block truncate" title={act.nombre_tenedor || "N/A"}>
                                  {act.nombre_tenedor || "N/A"}
                                </span>
                              </td>
                              <td className={`py-2 px-2 sm:px-2.5 font-bold leading-snug 2xl:whitespace-nowrap ${presentation.textClass}`}>
                                {presentation.label}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-center font-semibold text-foreground whitespace-nowrap">
                                {act.dias}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-right font-bold text-foreground tabular-nums whitespace-nowrap">
                                {formatCurrency(act.valor)}
                              </td>
                            </tr>
                          );
                        })}
                        {currCancRows.map(({ row: canc, canonicalType }: any, idx: number) => {
                          const presentation = MOVEMENT_PRESENTATION[canonicalType as keyof typeof MOVEMENT_PRESENTATION];
                          return (
                            <tr key={`curr-canc-${idx}`} className="hover:bg-muted/10">
                              <td className="py-2 px-2 sm:px-2.5 font-bold text-foreground whitespace-nowrap">
                                {canc.marquilla}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-muted-foreground max-w-[130px] sm:max-w-[175px] xl:max-w-[155px] 2xl:max-w-[210px]">
                                <span className="block truncate" title={canc.nombre_tenedor || "N/A"}>
                                  {canc.nombre_tenedor || "N/A"}
                                </span>
                              </td>
                              <td className={`py-2 px-2 sm:px-2.5 font-bold leading-snug 2xl:whitespace-nowrap ${presentation.textClass}`}>
                                {presentation.label}
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-center font-semibold text-foreground whitespace-nowrap">
                                {canc.dias_sin_facturar} (Inactivos)
                              </td>
                              <td className="py-2 px-2 sm:px-2.5 text-right font-bold text-foreground tabular-nums whitespace-nowrap">
                                {formatCurrency(canc.valor)}
                              </td>
                            </tr>
                          );
                        })}
                        <tr className="bg-muted/40 font-bold border-t border-border/50">
                          <td className="py-2 px-2 sm:px-2.5 text-foreground whitespace-nowrap" colSpan={2}>
                            TOTAL {currMonthName.toUpperCase()}
                          </td>
                          <td className="py-2 px-2 sm:px-2.5 text-foreground" colSpan={2}>
                            {formatMovementBreakdown(currSummary)}
                          </td>
                          <td className="py-2 px-2 sm:px-2.5 text-right text-foreground font-mono tabular-nums whitespace-nowrap">
                            {formatCurrency(val.abril?.neto || 0)}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 5. Financial Reconciliation Summary Card */}
          <div className="p-3.5 rounded-lg border border-border/60 bg-muted/[0.08] space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-caption font-bold text-foreground uppercase tracking-wider flex items-center gap-1.5">
                <span>🧮</span> Conciliación Financiera
              </span>
              <span
                className={`text-[11px] font-mono font-bold px-2 py-0.5 rounded ${
                  isPass
                    ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30"
                    : "bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/30"
                }`}
              >
                {isPass ? "PASS (Conciliado)" : "FAIL (Discrepancia)"}
              </span>
            </div>

            {/* Visual Formula Block */}
            <div className="bg-background border border-border/50 p-2.5 rounded-lg font-mono text-caption text-foreground text-center font-bold shadow-2xs overflow-x-auto">
              Novedades {prevMonthName} ({formatCurrency(val.marzo?.neto || 0)}) + Novedades {currMonthName} ({formatCurrency(val.abril?.neto || 0)}) {val.ajuste_tarifario_anual > 0 ? `+ Ajuste IPC (${formatCurrency(val.ajuste_tarifario_anual)}) ` : ""}= <span className="text-primary font-bold">{formatCurrency(val.resultado_final)}</span>
            </div>

            {/* Comparative Summary 3-Column Box */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1 text-caption">
              <div className="min-w-0 p-2 rounded bg-background border border-border/40">
                <span className="text-muted-foreground text-[10px] uppercase block font-semibold">Delta Real Prefactura</span>
                <span className="font-mono font-bold text-foreground text-body-sm tabular-nums whitespace-nowrap">{formatCurrency(val.diferencia)}</span>
              </div>
              <div className="min-w-0 p-2 rounded bg-background border border-border/40">
                <span className="text-muted-foreground text-[10px] uppercase block font-semibold">Delta Motor Calculado</span>
                <span className="font-mono font-bold text-primary text-body-sm tabular-nums whitespace-nowrap">{formatCurrency(val.resultado_final)}</span>
              </div>
              <div className="min-w-0 p-2 rounded bg-background border border-border/40">
                <span className="text-muted-foreground text-[10px] uppercase block font-semibold">Diferencia no justificada</span>
                <span className={`font-mono font-bold text-body-sm tabular-nums whitespace-nowrap ${isPass ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"}`}>
                  {formatCurrency(diffAbs)}
                </span>
              </div>
            </div>

            {/* Verdict Explanation */}
            <div className="text-[11px] leading-relaxed pt-1 space-y-1.5">
              <p className={`font-semibold ${isPass ? "text-emerald-700 dark:text-emerald-300" : "text-rose-700 dark:text-rose-300"}`}>
                {isPass
                  ? "Conciliación correcta. Las variaciones de la prefactura están justificadas por los movimientos auditados."
                  : "Discrepancia monetaria no justificada. La diferencia supera la tolerancia oficial de $1.00 COP."}
              </p>
              {val.motivo_status ? (
                <p className={isPass ? "text-muted-foreground" : "text-rose-700 dark:text-rose-300 bg-rose-500/10 p-2.5 rounded-lg border border-rose-500/20 font-medium"}>
                  {val.motivo_status}
                </p>
              ) : isPass ? (
                <p className="text-muted-foreground">
                  El delta real facturado ({formatCurrency(val.diferencia)}) coincide con el delta justificado por el motor ({formatCurrency(val.resultado_final)}) bajo el umbral oficial de tolerancia por redondeo (&le; {formatCurrency(val.tolerance ?? val.tolerancia_aplicada ?? 1.00)}), resultando en estado de auditoría exitoso <strong className="text-emerald-600 font-mono">PASS</strong>.
                </p>
              ) : (
                <p className="text-rose-700 dark:text-rose-300 bg-rose-500/10 p-2.5 rounded-lg border border-rose-500/20 font-medium">
                  Discrepancia no justificada detectada. El operador facturó {formatCurrency(val.diferencia)}, pero el motor solo justifica {formatCurrency(val.resultado_final)}. Existe una diferencia de <strong className="text-rose-600 font-mono">{formatCurrency(diffAbs)}</strong> que supera el umbral oficial de tolerancia de $1,00 COP (<strong className="text-rose-600 font-mono">FAIL</strong>).
                </p>
              )}
            </div>
          </div>

          {/* 6. Technical Audit Section (Rule Engine Traces - Progressive Disclosure) */}
          {showAuditRulesMode && (
            <div className="pt-2 border-t border-border/40 space-y-2.5 animate-in fade-in duration-200">
              <div className="flex items-center justify-between">
                <span className="text-caption font-bold text-foreground flex items-center gap-1.5">
                  <Shield className="h-3.5 w-3.5 text-amber-600" />
                  <span>Trazabilidad de Reglas Comerciales (Rule Engine)</span>
                </span>
                <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-700 dark:text-amber-300 text-[10px] font-mono font-bold">
                  Perfil Auditor / Técnico
                </span>
              </div>

              {val.trace?.evaluated_rules && val.trace.evaluated_rules.length > 0 ? (
                <div className="space-y-2">
                  {val.trace.evaluated_rules.map((rule: any, rIdx: number) => (
                    <RuleTraceCard
                      key={`trace-card-${rIdx}`}
                      rule={rule}
                      formatCurrency={formatCurrency}
                    />
                  ))}
                </div>
              ) : (
                <p className="text-caption text-muted-foreground italic">
                  No se registraron trazas individuales de reglas comerciales para esta categoría.
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
