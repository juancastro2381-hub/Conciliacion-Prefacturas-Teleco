"use client";

import Link from "next/link";
import { ArrowLeft, RefreshCw, Download, Play, Loader2, Lock } from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { ROUTES } from "@/lib/constants/routes";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { formatPeriodRange, getProviderLabel } from "@/lib/formatters";

interface ComparisonDetailHeaderProps {
  comparison: Comparison;
  onRefresh?: () => void;
  isRefreshing?: boolean;
  onRefetch?: () => void;
  isRefetching?: boolean;
}

export function ComparisonDetailHeader({
  comparison,
  onRefresh,
  isRefreshing = false,
  onRefetch,
  isRefetching = false,
}: ComparisonDetailHeaderProps) {
  
  // Validar si cuenta con todos los archivos cargados
  const filesMap = new Map(comparison.uploaded_files?.map((f) => [f.file_type, f]) || []);
  const hasAllFiles =
    filesMap.has("PREFACTURA_PREV") &&
    filesMap.has("PREFACTURA_CURR") &&
    filesMap.has("BACKUP_JD");

  const handleDownloadExcel = () => {
    const backendUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
    window.location.href = `${backendUrl}/api/v1/comparisons/${comparison.id}/export`;
  };

  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border/40 pb-5 select-none animate-in fade-in duration-300">
      <div className="space-y-2">
        {/* Back Link */}
        <Link
          href={ROUTES.COMPARISONS.LIST}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted-foreground hover:text-foreground transition-colors focus-visible:ring-1 focus-visible:ring-ring rounded px-1 -ml-1 py-0.5"
          aria-label="Volver al histórico de comparaciones"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Volver al histórico
        </Link>
        
        {/* Title & Badge */}
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-xl font-black tracking-tight text-foreground sm:text-2xl leading-none">
            {comparison.name}
          </h1>
          <EnterpriseBadge status={comparison.status} />
        </div>
        
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-caption text-muted-foreground">
          <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-primary/10 text-primary font-bold">
            {getProviderLabel(comparison.provider)}
          </span>
          <span className="font-semibold text-foreground">
            {formatPeriodRange(comparison.month_previous, comparison.month_current)}
          </span>
          <span className="text-border">•</span>
          <span className="text-[11px]">
            ID de auditoría: <span className="font-mono text-foreground font-semibold">{comparison.id}</span>
          </span>
        </div>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
        {/* Botón de Ejecución o Estado Bloqueado según ciclo de vida autoritativo */}
        {comparison.status === ComparisonStatus.COMPLETADA ? (
          <button
            type="button"
            disabled
            title="Comparación histórica cerrada. El recálculo ordinario está bloqueado."
            className="w-full sm:w-auto flex items-center justify-center gap-1.5 bg-muted text-muted-foreground border border-border font-bold px-4 py-2 rounded-lg text-body-sm cursor-not-allowed opacity-80"
          >
            <Lock className="h-3.5 w-3.5" />
            Histórico Cerrado
          </button>
        ) : comparison.status === ComparisonStatus.PROCESANDO ? (
          <button
            type="button"
            disabled
            title="Comparación actualmente en procesamiento."
            className="w-full sm:w-auto flex items-center justify-center gap-1.5 bg-muted text-muted-foreground border border-border font-bold px-4 py-2 rounded-lg text-body-sm cursor-not-allowed opacity-80"
          >
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            Procesando...
          </button>
        ) : (
          hasAllFiles &&
          onRefresh && (
            <button
              onClick={onRefresh}
              disabled={isRefreshing}
              className="w-full sm:w-auto flex items-center justify-center gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold px-4 py-2 rounded-lg text-body-sm transition-all shadow-xs disabled:opacity-50 hover:scale-[1.01] active:scale-[0.99] cursor-pointer"
            >
              {isRefreshing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5 fill-current" />
              )}
              Ejecutar Conciliación
            </button>
          )
        )}

        {comparison.status === ComparisonStatus.COMPLETADA && (
          <button
            onClick={handleDownloadExcel}
            className="w-full sm:w-auto flex items-center justify-center gap-1.5 bg-primary hover:bg-primary/95 text-primary-foreground font-bold px-4 py-2 rounded-lg text-body-sm transition-all shadow-xs hover:scale-[1.01] active:scale-[0.99]"
          >
            <Download className="h-3.5 w-3.5" />
            Descargar Excel
          </button>
        )}

        {/* Botón de actualizar para polling manual o recarga de datos en cualquier estado */}
        {onRefetch && (
          <button
            disabled={isRefetching}
            onClick={onRefetch}
            className="w-full sm:w-auto flex items-center justify-center gap-1.5 px-3 py-2 border border-border hover:bg-muted text-foreground font-bold rounded-lg text-body-sm transition-colors disabled:opacity-50"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", isRefetching ? "animate-spin" : "")} />
            Actualizar
          </button>
        )}
      </div>
    </div>
  );
}

function cn(...classes: any[]) {
  return classes.filter(Boolean).join(" ");
}
