"use client";

import React from "react";
import { 
  CheckCircle2, 
  FileCheck,
  Cpu,
  ShieldCheck,
  Loader2,
  AlertCircle
} from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";

interface ComparisonDetailTimelineProps {
  comparison: Comparison;
}

export function ComparisonDetailTimeline({ comparison }: ComparisonDetailTimelineProps) {
  const { status, created_at, completed_at } = comparison;

  const filesMap = new Map(comparison.uploaded_files?.map((f) => [f.file_type, f]) || []);
  const filesCount = filesMap.size;
  const hasAllFiles = filesCount === 3;

  const formatDateTime = (dateStr: string) => {
    return new Date(dateStr).toLocaleString("es-ES", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const steps = [
    {
      id: "created",
      title: "1. Registro",
      subtitle: "Inicializado",
      isDone: true,
      isActive: false,
      isError: false,
      date: formatDateTime(created_at),
      icon: CheckCircle2
    },
    {
      id: "files",
      title: "2. Archivos",
      subtitle: `${filesCount}/3 Cargados`,
      isDone: filesCount > 0,
      isActive: filesCount === 0 && status === ComparisonStatus.BORRADOR,
      isError: false,
      date: filesCount === 3 ? "Completos" : `${filesCount}/3`,
      icon: FileCheck
    },
    {
      id: "validated",
      title: "3. Preparación",
      subtitle: hasAllFiles ? "Archivos Listos" : "Pendiente",
      isDone: hasAllFiles,
      isActive: filesCount > 0 && filesCount < 3,
      isError: false,
      date: hasAllFiles ? "OK" : "Espera",
      icon: ShieldCheck
    },
    {
      id: "engine",
      title: "4. Motor",
      subtitle: status === ComparisonStatus.COMPLETADA ? "Ejecutado" : hasAllFiles ? "Listo" : "Pendiente",
      isDone: status === ComparisonStatus.COMPLETADA,
      isActive: status === ComparisonStatus.PROCESANDO,
      isError: status === ComparisonStatus.ERROR,
      date: status === ComparisonStatus.COMPLETADA ? "Completado" : null,
      icon: Cpu
    },
    {
      id: "result",
      title: "5. Resultado",
      subtitle: status === ComparisonStatus.COMPLETADA ? "Conciliado" : "En Espera",
      isDone: status === ComparisonStatus.COMPLETADA,
      isActive: status === ComparisonStatus.PROCESANDO,
      isError: status === ComparisonStatus.ERROR,
      date: completed_at ? formatDateTime(completed_at) : null,
      icon: CheckCircle2
    }
  ];

  let progressPercentage = 20;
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
    <div className="p-3.5 rounded-xl border border-border/70 bg-card shadow-2xs space-y-3">
      {/* Top Header & Mini Progress Bar */}
      <div className="flex items-center justify-between text-caption font-bold">
        <span className="text-muted-foreground uppercase tracking-wider text-[11px]">
          Flujo de Auditoría y Validación
        </span>
        <span className="font-mono text-primary text-[11px]">
          Progreso: {progressPercentage}%
        </span>
      </div>

      <div className="h-1.5 w-full bg-muted/60 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-300 ${
            status === ComparisonStatus.COMPLETADA 
              ? "bg-emerald-500" 
              : status === ComparisonStatus.ERROR 
              ? "bg-rose-500" 
              : "bg-primary"
          }`}
          style={{ width: `${progressPercentage}%` }}
        />
      </div>

      {/* Horizontal Steps Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 pt-1">
        {steps.map((step) => {
          const Icon = step.icon;
          const isCurrent = step.isActive;
          const isDone = step.isDone;

          return (
            <div
              key={step.id}
              className={`p-2 rounded-lg border text-caption transition-all flex items-center gap-2 ${
                step.isError
                  ? "bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-300"
                  : isDone
                  ? "bg-emerald-500/[0.05] border-emerald-500/20 text-foreground"
                  : isCurrent
                  ? "bg-primary/10 border-primary/30 text-primary font-bold animate-pulse"
                  : "bg-muted/15 border-border/40 text-muted-foreground opacity-75"
              }`}
            >
              <div className={`p-1 rounded-full shrink-0 ${isDone ? "text-emerald-600 dark:text-emerald-400" : isCurrent ? "text-primary" : "text-muted-foreground"}`}>
                {isCurrent ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Icon className="h-3.5 w-3.5" />
                )}
              </div>
              <div className="min-w-0">
                <p className="text-[11px] font-bold truncate leading-tight">
                  {step.title}
                </p>
                <p className="text-[10px] text-muted-foreground truncate leading-tight">
                  {step.subtitle}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
