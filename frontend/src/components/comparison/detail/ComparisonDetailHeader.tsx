import Link from "next/link";
import { ArrowLeft, RefreshCw, Download } from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { STATUS_STYLING } from "@/lib/constants/status";
import { ROUTES } from "@/lib/constants/routes";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

interface ComparisonDetailHeaderProps {
  comparison: Comparison;
  onRefresh?: () => void;
  isRefreshing?: boolean;
}

export function ComparisonDetailHeader({
  comparison,
  onRefresh,
  isRefreshing = false,
}: ComparisonDetailHeaderProps) {
  const statusStyle = STATUS_STYLING[comparison.status];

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
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            {comparison.name}
          </h1>
          <Badge variant="outline" className={statusStyle.badgeClass}>
            {statusStyle.label}
          </Badge>
        </div>
        
        <p className="text-sm text-muted-foreground">
          ID: <span className="font-mono text-xs">{comparison.id}</span>
        </p>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
        {comparison.status === ComparisonStatus.COMPLETADA && (
          <Button
            onClick={handleDownloadExcel}
            className="w-full sm:w-auto gap-2 bg-emerald-600 hover:bg-emerald-700 text-white border-0 font-semibold shadow-xs"
          >
            <Download className="h-4 w-4" />
            Descargar Excel
          </Button>
        )}

        {onRefresh && (
          <Button
            variant="outline"
            disabled={isRefreshing}
            onClick={onRefresh}
            className="w-full sm:w-auto gap-2"
          >
            <RefreshCw className={`h-4 w-4 ${isRefreshing ? "animate-spin" : ""}`} />
            Actualizar
          </Button>
        )}
      </div>
    </div>
  );
}

