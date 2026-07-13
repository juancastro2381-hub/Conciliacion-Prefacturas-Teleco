"use client";

import { 
  CheckCircle2, 
  Clock, 
  AlertCircle, 
  Loader2, 
  FileCheck,
  Cpu
} from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";

interface ComparisonDetailTimelineProps {
  comparison: Comparison;
}

export function ComparisonDetailTimeline({ comparison }: ComparisonDetailTimelineProps) {
  const { status, created_at, completed_at } = comparison;

  // Analizar archivos reales cargados
  const filesMap = new Map(comparison.uploaded_files?.map((f) => [f.file_type, f]) || []);
  const hasPrev = filesMap.has("PREFACTURA_PREV");
  const hasCurr = filesMap.has("PREFACTURA_CURR");
  const hasBackup = filesMap.has("BACKUP_JD");
  const filesCount = filesMap.size;
  const hasAllFiles = filesCount === 3;

  // Formateador de fechas
  const formatDateTime = (dateStr: string) => {
    return new Date(dateStr).toLocaleString("es-ES", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  // Etapas del proceso de conciliación 100% data-driven
  const steps = [
    {
      id: "created",
      title: "Comparación Creada",
      desc: "El registro inicial de la conciliación ha sido creado en borrador.",
      isDone: true,
      isActive: false,
      isError: false,
      date: formatDateTime(created_at),
      icon: CheckCircle2
    },
    {
      id: "uploaded",
      title: "Archivos Cargados",
      desc: "Mapeo de prefacturas y novedades asociadas al proceso.",
      isDone: filesCount > 0,
      isActive: filesCount === 0 && status === ComparisonStatus.BORRADOR,
      isError: false,
      date: filesCount > 0 ? `${filesCount} / 3 cargados` : "Pendiente de carga",
      icon: FileCheck
    },
    {
      id: "validated",
      title: "Archivos Validados",
      desc: "Diagnóstico de consistencia y validación de período completo.",
      isDone: hasAllFiles,
      isActive: filesCount > 0 && filesCount < 3 && status === ComparisonStatus.BORRADOR,
      isError: false,
      date: hasAllFiles ? "Verificados" : "Pendiente",
      icon: ShieldCheckIcon
    },
    {
      id: "engine_ready",
      title: "Motor Listo",
      desc: "Estado del motor disponible para ejecutar el cruce matemático.",
      isDone: status === ComparisonStatus.COMPLETADA,
      isActive: hasAllFiles && (status === ComparisonStatus.PROCESANDO || status === ComparisonStatus.BORRADOR),
      isError: status === ComparisonStatus.ERROR,
      date: status === ComparisonStatus.COMPLETADA 
        ? "Ejecutado" 
        : status === ComparisonStatus.ERROR 
        ? "Falla" 
        : hasAllFiles 
        ? "Disponible" 
        : "Pendiente",
      icon: Cpu
    },
    {
      id: "results_generated",
      title: "Resultado Generado",
      desc: "Auditoría completada exitosamente y reporte Excel disponible.",
      isDone: status === ComparisonStatus.COMPLETADA,
      isActive: status === ComparisonStatus.PROCESANDO,
      isError: status === ComparisonStatus.ERROR,
      date: completed_at ? formatDateTime(completed_at) : null,
      icon: CheckCircle2
    }
  ];

  // Calcular porcentaje de progreso global real
  let progressPercentage = 20; // creado
  if (filesCount > 0 && filesCount < 3) {
    progressPercentage = 40;
  } else if (hasAllFiles && status === ComparisonStatus.BORRADOR) {
    progressPercentage = 60;
  } else if (status === ComparisonStatus.PROCESANDO) {
    progressPercentage = 80;
  } else if (status === ComparisonStatus.COMPLETADA) {
    progressPercentage = 100;
  } else if (status === ComparisonStatus.ERROR) {
    progressPercentage = 80;
  }

  return (
    <EnterpriseCard title="Línea de Progreso del Proceso" subtitle="Flujo completo de auditoría y conciliación">
      <div className="space-y-6">
        {/* Progress Bar superior */}
        <div className="space-y-2 select-none">
          <div className="flex justify-between text-caption font-bold text-muted-foreground uppercase tracking-wider">
            <span>Progreso Global</span>
            <span className="font-mono">{progressPercentage}%</span>
          </div>
          <div className="h-1.5 w-full bg-muted rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${
                status === ComparisonStatus.COMPLETADA 
                  ? "bg-emerald-500" 
                  : status === ComparisonStatus.ERROR 
                  ? "bg-rose-500" 
                  : "bg-primary"
              }`}
              style={{ width: `${progressPercentage}%` }}
              role="progressbar"
            />
          </div>
        </div>

        {/* Steps del Timeline */}
        <div className="relative border-l border-border/80 pl-6 ml-3 space-y-6">
          {steps.map((step) => {
            const Icon = step.icon;

            // Clases de color del paso
            let iconWrapperClass = "bg-muted text-muted-foreground border-border/60";
            if (step.isError) {
              iconWrapperClass = "bg-rose-500/10 text-rose-600 border-rose-500/20";
            } else if (step.isDone) {
              iconWrapperClass = "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
            } else if (step.isActive) {
              iconWrapperClass = "bg-primary/10 text-primary border-primary/20 animate-pulse";
            }

            return (
              <div key={step.id} className="relative group animate-in fade-in duration-200">
                {/* Circulo del icono */}
                <span className={`absolute -left-9 top-0.5 flex h-6 w-6 items-center justify-center rounded-full border shadow-2xs ${iconWrapperClass}`}>
                  {step.isActive && step.id === "engine_ready" ? (
                    <Loader2 className="h-3 w-3 animate-spin text-primary" />
                  ) : (
                    <Icon className="h-3.5 w-3.5" />
                  )}
                </span>
                
                {/* Contenido del paso */}
                <div className="space-y-0.5 select-all">
                  <div className="flex items-center justify-between gap-4">
                    <h4 className={`text-body-sm font-bold ${step.isDone ? "text-foreground" : "text-muted-foreground"}`}>
                      {step.title}
                    </h4>
                    {step.date && (
                      <span className="text-caption font-bold text-muted-foreground uppercase bg-muted px-1.5 py-0.5 rounded-md">
                        {step.date}
                      </span>
                    )}
                  </div>
                  <p className="text-caption text-muted-foreground/80 leading-relaxed">
                    {step.desc}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </EnterpriseCard>
  );
}

// Icono auxiliar de escudo
function ShieldCheckIcon(props: React.ComponentProps<"svg">) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      fill="none"
      viewBox="0 0 24 24"
      strokeWidth={2}
      stroke="currentColor"
      className={props.className}
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M9 12.75 11.25 15 15 9.75m-3-7.036A11.959 11.959 0 0 1 3.598 6 11.99 11.99 0 0 0 3 9.749c0 5.592 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.57-.599-3.75A11.952 11.952 0 0 1 12 5.714Z"
      />
    </svg>
  );
}
