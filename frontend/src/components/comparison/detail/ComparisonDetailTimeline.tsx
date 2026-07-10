import { CheckCircle2, Clock, AlertCircle, PlayCircle, Loader2 } from "lucide-react";
import { ComparisonStatus } from "@/types/comparison";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface ComparisonDetailTimelineProps {
  status: ComparisonStatus;
  createdAt: string;
  completedAt: string | null;
  executionTime?: number | null;
}

export function ComparisonDetailTimeline({
  status,
  createdAt,
  completedAt,
  executionTime,
}: ComparisonDetailTimelineProps) {
  // Determine progress percentage and color
  let progressPercentage = 25;
  let progressColor = "bg-primary";

  if (status === ComparisonStatus.PROCESANDO) {
    progressPercentage = 65;
    progressColor = "bg-blue-500 animate-pulse";
  } else if (status === ComparisonStatus.COMPLETADA) {
    progressPercentage = 100;
    progressColor = "bg-emerald-500";
  } else if (status === ComparisonStatus.ERROR) {
    progressPercentage = 100;
    progressColor = "bg-destructive";
  }

  const formattedCreatedDate = new Date(createdAt).toLocaleString("es-ES", {
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const formattedCompletedDate = completedAt
    ? new Date(completedAt).toLocaleString("es-ES", {
        year: "numeric",
        month: "long",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : null;

  return (
    <Card className="border border-border/50 shadow-xs select-none">
      <CardHeader className="pb-4">
        <CardTitle className="text-base font-semibold">Timeline del Proceso</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        {/* Progress Bar */}
        <div className="space-y-2">
          <div className="flex justify-between text-xs font-semibold text-muted-foreground">
            <span>Progreso</span>
            <span>{progressPercentage}%</span>
          </div>
          <div className="h-2 w-full bg-muted rounded-full overflow-hidden">
            <div
              className={cn("h-full rounded-full transition-all duration-500", progressColor)}
              style={{ width: `${progressPercentage}%` }}
              role="progressbar"
              aria-valuenow={progressPercentage}
              aria-valuemin={0}
              aria-valuemax={100}
            />
          </div>
        </div>

        {/* Vertical Timeline Steps */}
        <div className="relative border-l border-border pl-6 ml-3 space-y-6">
          {/* Step 1: Created */}
          <div className="relative">
            <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600 ring-4 ring-background dark:ring-card">
              <CheckCircle2 className="h-4 w-4" />
            </span>
            <div>
              <h4 className="text-sm font-semibold text-foreground">Comparación Creada</h4>
              <p className="text-xs text-muted-foreground mt-0.5">{formattedCreatedDate}</p>
              <p className="text-xs text-muted-foreground/80 mt-1">
                La comparación se inicializó en el sistema en estado Borrador.
              </p>
            </div>
          </div>

          {/* Step 2: Files Uploaded */}
          <div className="relative">
            {status === ComparisonStatus.BORRADOR ? (
              <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-amber-50/10 border border-amber-200 text-amber-500 ring-4 ring-background dark:ring-card animate-pulse">
                <Clock className="h-3.5 w-3.5" />
              </span>
            ) : (
              <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600 ring-4 ring-background dark:ring-card">
                <CheckCircle2 className="h-4 w-4" />
              </span>
            )}
            <div>
              <h4 className="text-sm font-semibold text-foreground">Archivos de Prefactura Subidos</h4>
              <p className="text-xs text-muted-foreground mt-0.5">
                {status === ComparisonStatus.BORRADOR
                  ? "Esperando carga de archivos..."
                  : "Archivos vinculados al registro."}
              </p>
              <p className="text-xs text-muted-foreground/80 mt-1">
                Se requiere cargar las prefacturas del mes anterior y mes actual del proveedor.
              </p>
            </div>
          </div>

          {/* Step 3: Processing / Analysis */}
          <div className="relative">
            {status === ComparisonStatus.COMPLETADA ? (
              <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600 ring-4 ring-background dark:ring-card">
                <CheckCircle2 className="h-4 w-4" />
              </span>
            ) : status === ComparisonStatus.ERROR ? (
              <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-destructive/10 text-destructive ring-4 ring-background dark:ring-card">
                <AlertCircle className="h-4 w-4" />
              </span>
            ) : status === ComparisonStatus.PROCESANDO ? (
              <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-blue-500/10 text-blue-600 ring-4 ring-background dark:ring-card">
                <Loader2 className="h-4 w-4 animate-spin" />
              </span>
            ) : (
              <span className="absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-muted text-muted-foreground ring-4 ring-background dark:ring-card">
                <PlayCircle className="h-4 w-4" />
              </span>
            )}
            <div>
              <h4 className="text-sm font-semibold text-foreground">Análisis de Conciliación</h4>
              {formattedCompletedDate && (
                <p className="text-xs text-muted-foreground mt-0.5">{formattedCompletedDate}</p>
              )}
              {executionTime !== null && executionTime !== undefined && (
                <p className="text-xs text-emerald-600 font-medium mt-0.5">
                  Tiempo de ejecución: {executionTime} segundos.
                </p>
              )}
              <p className="text-xs text-muted-foreground/80 mt-1">
                {status === ComparisonStatus.COMPLETADA
                  ? "Procesamiento de prefacturas finalizado con éxito."
                  : status === ComparisonStatus.ERROR
                  ? "Ocurrió un error al procesar las facturas de telecomunicaciones."
                  : status === ComparisonStatus.PROCESANDO
                  ? "Analizando discrepancias e inconsistencias de facturación..."
                  : "Pendiente de procesamiento."}
              </p>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
