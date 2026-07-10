"use client";

import { useState } from "react";
import { FileSpreadsheet, UploadCloud, CheckCircle2, Loader2, RefreshCw } from "lucide-react";
import { Comparison, ComparisonStatus } from "@/types/comparison";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";

interface ComparisonDetailFilesProps {
  comparison: Comparison;
  onUploadSuccess: () => void;
}

export function ComparisonDetailFiles({
  comparison,
  onUploadSuccess,
}: ComparisonDetailFilesProps) {
  const [uploadingType, setUploadingType] = useState<string | null>(null);

  // Mapear archivos cargados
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
      console.error(err);
      notify.error(err.detail || "Falla al subir el archivo.");
    } finally {
      setUploadingType(null);
      // Reset input value to allow uploading the same file again
      event.target.value = "";
    }
  };

  const formatSize = (bytes?: number | null) => {
    if (!bytes) return "Tamaño desconocido";
    const kb = bytes / 1024;
    if (kb < 1024) return `${kb.toFixed(1)} KB`;
    const mb = kb / 1024;
    return `${mb.toFixed(1)} MB`;
  };

  const isLocked =
    comparison.status === ComparisonStatus.PROCESANDO ||
    comparison.status === ComparisonStatus.COMPLETADA;

  return (
    <Card className="border border-border/50 shadow-xs select-none">
      <CardHeader className="pb-4">
        <CardTitle className="text-base font-semibold">Archivos de Conciliación</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-3">
          {fileConfigs.map((cfg) => {
            const uploadedFile = filesMap.get(cfg.type);
            const isUploading = uploadingType === cfg.type;

            return (
              <div
                key={cfg.type}
                className={`p-3 border rounded-xl transition-all duration-200 ${
                  uploadedFile
                    ? "border-emerald-500/20 bg-emerald-500/[0.02] hover:bg-emerald-500/[0.04]"
                    : "border-border/60 hover:border-muted-foreground/30 bg-muted/5 hover:bg-muted/10"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-2.5 min-w-0">
                    <div
                      className={`p-2 rounded-lg shrink-0 ${
                        uploadedFile
                          ? "bg-emerald-500/10 text-emerald-600"
                          : "bg-muted text-muted-foreground/80"
                      }`}
                    >
                      <FileSpreadsheet className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                        {cfg.title}
                      </p>
                      {uploadedFile ? (
                        <div className="mt-0.5">
                          <p className="text-sm font-semibold text-foreground truncate max-w-[280px]">
                            {uploadedFile.file_name}
                          </p>
                          <p className="text-[10px] text-muted-foreground mt-0.5">
                            Tamaño: {formatSize(uploadedFile.file_size)} |{" "}
                            {new Date(uploadedFile.uploaded_at).toLocaleDateString()}{" "}
                            {new Date(uploadedFile.uploaded_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </p>
                        </div>
                      ) : (
                        <p className="text-xs text-muted-foreground/80 italic mt-0.5 truncate">
                          {cfg.placeholder}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="shrink-0">
                    {isUploading ? (
                      <div className="p-2">
                        <Loader2 className="h-4 w-4 text-primary animate-spin" />
                      </div>
                    ) : uploadedFile ? (
                      <div className="flex items-center gap-1.5">
                        <CheckCircle2 className="h-5 w-5 text-emerald-500 shrink-0" />
                        {!isLocked && (
                          <label className="cursor-pointer p-1.5 rounded-lg hover:bg-muted text-muted-foreground hover:text-foreground transition-colors">
                            <RefreshCw className="h-3.5 w-3.5" />
                            <input
                              type="file"
                              accept=".xlsx"
                              className="hidden"
                              onChange={(e) => handleFileChange(cfg.type, e)}
                            />
                          </label>
                        )}
                      </div>
                    ) : (
                      !isLocked && (
                        <label className="cursor-pointer flex items-center justify-center p-2 rounded-lg border border-dashed border-muted-foreground/35 hover:border-primary/50 text-muted-foreground hover:text-primary hover:bg-primary/5 transition-all">
                          <UploadCloud className="h-4 w-4" />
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
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}
