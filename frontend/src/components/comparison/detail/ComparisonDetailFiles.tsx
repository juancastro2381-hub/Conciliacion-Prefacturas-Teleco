"use client";

import React, { useState } from "react";
import { 
  FileSpreadsheet, 
  UploadCloud, 
  RefreshCw, 
  Download, 
  Loader2 
} from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { formatSize } from "@/lib/formatters";

interface ComparisonDetailFilesProps {
  comparison: Comparison;
  onUploadSuccess: () => void;
}

export function ComparisonDetailFiles({
  comparison,
  onUploadSuccess,
}: ComparisonDetailFilesProps) {
  const [uploadingType, setUploadingType] = useState<string | null>(null);

  // Mapear archivos reales cargados
  const filesMap = new Map(
    comparison.uploaded_files?.map((f) => [f.file_type, f]) || []
  );

  const fileConfigs = [
    {
      type: "PREFACTURA_PREV",
      title: "Prefactura Mes Anterior",
      placeholder: `Prefactura_${comparison.provider}_${comparison.month_previous.substring(0, 7)}.xlsx`,
    },
    {
      type: "PREFACTURA_CURR",
      title: "Prefactura Mes Actual",
      placeholder: `Prefactura_${comparison.provider}_${comparison.month_current.substring(0, 7)}.xlsx`,
    },
    {
      type: "BACKUP_JD",
      title: "Backup JD Novedades",
      placeholder: "BackUp_JD.xlsx",
    },
  ];

  const handleFileChange = async (
    fileType: string,
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!file.name.endsWith(".xlsx")) {
      notify.error("Formato de archivo inválido. Solo se admiten archivos Excel (.xlsx).");
      return;
    }

    setUploadingType(fileType);
    try {
      await ComparisonService.uploadFile(comparison.id, fileType, file);
      notify.success(`Archivo para "${fileType}" subido exitosamente.`);
      onUploadSuccess();
    } catch (err: any) {
      const msg =
        typeof err?.detail === "string"
          ? err.detail
          : "No fue posible modificar el archivo por restricciones del ciclo de vida.";
      notify.error(msg);
      if (err?.status === 409) {
        onUploadSuccess();
      }
    } finally {
      setUploadingType(null);
      event.target.value = "";
    }
  };

  const handleDownloadFile = (fileType: string) => {
    const backendUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
    window.location.href = `${backendUrl}/api/v1/comparisons/${comparison.id}/files/${fileType}`;
  };

  const isLocked =
    comparison.status === ComparisonStatus.PROCESANDO ||
    comparison.status === ComparisonStatus.COMPLETADA;

  return (
    <div className="space-y-4 select-none text-body">
      <div className="flex items-center justify-between">
        <h3 className="text-body-sm font-bold text-foreground uppercase tracking-wider">Gestor Documental</h3>
        <span className="text-caption text-muted-foreground font-bold">
          {filesMap.size} de 3 cargados
        </span>
      </div>

      {comparison.status === ComparisonStatus.COMPLETADA && (
        <p className="text-caption text-muted-foreground bg-muted/40 border border-border/50 rounded-md px-3 py-2">
          Comparación histórica cerrada: los archivos originales son inmutables y solo están disponibles para descarga.
        </p>
      )}
      {comparison.status === ComparisonStatus.PROCESANDO && (
        <p className="text-caption text-muted-foreground bg-muted/40 border border-border/50 rounded-md px-3 py-2">
          Cálculo en proceso: carga y reemplazo de archivos bloqueados temporalmente.
        </p>
      )}

      <div className="space-y-3">
        {fileConfigs.map((cfg) => {
          const uploadedFile = filesMap.get(cfg.type);
          const isUploading = uploadingType === cfg.type;

          return (
            <EnterpriseCard 
              key={cfg.type}
              className={uploadedFile ? "border-emerald-500/10 bg-emerald-500/[0.01]" : "border-border/60"}
            >
              <div className="flex flex-col gap-3">
                {/* Header card file info */}
                <div className="flex items-start gap-3">
                  <div className={`p-2 rounded-lg shrink-0 ${uploadedFile ? "bg-emerald-500/10 text-emerald-600" : "bg-muted text-muted-foreground"}`}>
                    <FileSpreadsheet className="h-5 w-5" />
                  </div>
                  
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <p className="text-caption font-bold text-muted-foreground uppercase tracking-wider">{cfg.title}</p>
                    {uploadedFile ? (
                      <div>
                        <p className="text-body-sm font-bold text-foreground truncate max-w-[200px]" title={uploadedFile.file_name}>
                          {uploadedFile.file_name}
                        </p>
                        <p className="text-caption text-muted-foreground font-medium">
                          {formatSize(uploadedFile.file_size)} • {new Date(uploadedFile.uploaded_at).toLocaleDateString()}
                        </p>
                      </div>
                    ) : (
                      <p className="text-caption text-muted-foreground/80 italic truncate">
                        {cfg.placeholder}
                      </p>
                    )}
                  </div>

                  {/* Badge de estado */}
                  <div className="shrink-0">
                    {uploadedFile ? (
                      <EnterpriseBadge status="PASS">Cargado</EnterpriseBadge>
                    ) : (
                      <EnterpriseBadge status="BORRADOR">Pendiente</EnterpriseBadge>
                    )}
                  </div>
                </div>

                {/* Acciones del archivo */}
                <div className="flex items-center justify-between border-t border-border/40 pt-2.5 mt-1">
                  <div className="flex gap-2">
                    {uploadedFile && (
                      <button
                        onClick={() => handleDownloadFile(cfg.type)}
                        className="flex items-center gap-1 text-caption font-bold text-primary hover:text-primary/85 transition-colors bg-primary/5 hover:bg-primary/10 px-2 py-1 rounded-md border border-primary/10"
                      >
                        <Download className="h-3 w-3" />
                        Descargar
                      </button>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    {isUploading ? (
                      <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                        <Loader2 className="h-3 w-3 animate-spin text-primary" />
                        Cargando
                      </div>
                    ) : uploadedFile ? (
                      !isLocked && (
                        <label className="cursor-pointer flex items-center gap-1 text-caption font-bold text-foreground hover:text-primary transition-colors bg-muted hover:bg-muted/80 px-2.5 py-1.5 rounded-md border border-border">
                          <RefreshCw className="h-3 w-3" />
                          Reemplazar
                          <input
                            type="file"
                            accept=".xlsx"
                            className="hidden"
                            onChange={(e) => handleFileChange(cfg.type, e)}
                          />
                        </label>
                      )
                    ) : (
                      !isLocked && (
                        <label className="cursor-pointer flex items-center gap-1.5 text-caption font-bold bg-primary hover:bg-primary/95 text-primary-foreground px-2.5 py-1.5 rounded-md shadow-2xs hover:scale-[1.01] active:scale-[0.99] transition-all">
                          <UploadCloud className="h-3.5 w-3.5" />
                          Subir Archivo
                          <input
                            type="file"
                            accept=".xlsx"
                            className="hidden"
                            onChange={(e) => handleFileChange(cfg.type, e)}
                          />
                        </label>
                      )
                    )}
                  </div>
                </div>
              </div>
            </EnterpriseCard>
          );
        })}
      </div>
    </div>
  );
}
