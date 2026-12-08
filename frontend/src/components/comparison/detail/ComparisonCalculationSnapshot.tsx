"use client";

import { useState } from "react";
import {
  ShieldCheck,
  ChevronDown,
  ChevronUp,
  Copy,
  Check,
  Cpu,
  FileText,
  Calendar,
  Layers,
  Percent,
  Hash,
  Clock,
  Shield
} from "lucide-react";
import { notify } from "@/lib/services/notify";

interface ComparisonCalculationSnapshotProps {
  comparison: any;
}

export function ComparisonCalculationSnapshot({
  comparison,
}: ComparisonCalculationSnapshotProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [copiedFingerprint, setCopiedFingerprint] = useState(false);

  const snapshot = comparison?.results?._snapshot;
  const trace = comparison?.results?._trace;

  // Fallback seguro si es una comparación legacy sin snapshot (Requisito 15 de gobernanza)
  const isLegacy = !snapshot;
  const engineVersion = snapshot?.engine_version || "UNKNOWN — legacy comparison";
  const rulesVersion = snapshot?.rules_version || "UNKNOWN — legacy comparison";
  const parserVersion = snapshot?.parser_version || "UNKNOWN — legacy comparison";
  const movementContractVersion = snapshot?.movement_contract_version || "UNKNOWN — legacy comparison";
  const commercialCalendarVersion = snapshot?.commercial_calendar_version || "1.0.0";
  const toleranceModelVersion = snapshot?.tolerance_model_version || (isLegacy ? "legacy record — unavailable" : "1.1.0");
  const fingerprint = snapshot?.configuration_fingerprint || "UNKNOWN — legacy comparison (sin huella digital)";
  const filesSnapshot = snapshot?.files_snapshot || [];
  const calculationTimestamp = snapshot?.calculation_timestamp || comparison?.completed_at;
  const ipcRate = snapshot?.annual_ipc_rate !== undefined ? `${(snapshot.annual_ipc_rate * 100).toFixed(2)}%` : "0.00%";

  const handleCopyFingerprint = () => {
    if (!fingerprint || fingerprint.startsWith("N/A") || fingerprint.startsWith("UNKNOWN")) return;
    navigator.clipboard.writeText(fingerprint);
    setCopiedFingerprint(true);
    notify.success("Huella digital SHA-256 copiada al portapapeles.");
    setTimeout(() => setCopiedFingerprint(false), 2500);
  };

  return (
    <div className="border border-border/60 rounded-xl bg-card overflow-hidden shadow-2xs transition-all">
      {/* Header Colapsable */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between p-4 sm:p-5 text-left bg-muted/10 hover:bg-muted/20 transition-colors cursor-pointer select-none"
      >
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-primary/10 text-primary border border-primary/20">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h4 className="text-body font-bold text-foreground">
                Snapshot de Cálculo & Trazabilidad Forense
              </h4>
              <span className="px-2 py-0.5 rounded-full text-caption font-semibold bg-primary/10 text-primary border border-primary/20">
                {isLegacy ? "Registro Legado" : "Trazabilidad Inmutable"}
              </span>
              <span className="px-2 py-0.5 rounded-full text-caption font-semibold bg-muted text-muted-foreground border border-border/40">
                Engine v{engineVersion}
              </span>
            </div>
            <p className="text-caption text-muted-foreground mt-0.5">
              Huella digital inmutable y metadatos de configuración autoritativos del cálculo
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-muted-foreground">
          <span className="text-caption font-semibold hidden sm:inline">
            {isExpanded ? "Ocultar detalles" : "Ver trazabilidad"}
          </span>
          {isExpanded ? (
            <ChevronUp className="h-4 w-4" />
          ) : (
            <ChevronDown className="h-4 w-4" />
          )}
        </div>
      </button>

      {/* Contenido Expandible */}
      {isExpanded && (
        <div className="p-4 sm:p-5 border-t border-border/40 space-y-5 bg-card/60 animate-in fade-in duration-200">
          {/* Huella Digital SHA-256 */}
          <div className="p-3.5 bg-muted/20 border border-border/60 rounded-lg space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-caption font-bold text-muted-foreground uppercase tracking-wider">
                <Hash className="h-3.5 w-3.5 text-primary" />
                <span>Configuration Fingerprint (SHA-256)</span>
              </div>
              <button
                onClick={handleCopyFingerprint}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-background hover:bg-muted text-caption font-semibold text-foreground border border-border/60 transition-all cursor-pointer shadow-2xs"
                title="Copiar huella digital completa"
              >
                {copiedFingerprint ? (
                  <>
                    <Check className="h-3 w-3 text-emerald-500" />
                    <span className="text-emerald-600 dark:text-emerald-400">Copiado</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3 w-3 text-muted-foreground" />
                    <span>Copiar Hash</span>
                  </>
                )}
              </button>
            </div>
            <div className="font-mono text-caption text-foreground/90 break-all bg-background/80 p-2.5 rounded border border-border/40 select-all">
              {fingerprint}
            </div>
          </div>

          {/* Grid de Versionamiento y Configuración */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 text-body-sm">
            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <Cpu className="h-3.5 w-3.5 text-primary" />
                <span>Calculation Engine</span>
              </div>
              <div className="font-bold text-foreground">v{engineVersion}</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <Shield className="h-3.5 w-3.5 text-amber-500" />
                <span>Matriz de Reglas</span>
              </div>
              <div className="font-bold text-foreground">v{rulesVersion} (R-001..R-004)</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <FileText className="h-3.5 w-3.5 text-blue-500" />
                <span>Parser Hardened</span>
              </div>
              <div className="font-bold text-foreground">v{parserVersion}</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <Layers className="h-3.5 w-3.5 text-purple-500" />
                <span>Movement Contract</span>
              </div>
              <div className="font-bold text-foreground">v{movementContractVersion}</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <Calendar className="h-3.5 w-3.5 text-emerald-500" />
                <span>Calendario Comercial</span>
              </div>
              <div className="font-bold text-foreground">v{commercialCalendarVersion} (30 días/mes)</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <Percent className="h-3.5 w-3.5 text-indigo-500" />
                <span>Tasa Anual IPC</span>
              </div>
              <div className="font-bold text-foreground">{ipcRate}</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <ShieldCheck className="h-3.5 w-3.5 text-rose-500" />
                <span>Modelo Tolerancia</span>
              </div>
              <div className="font-bold text-foreground">v{toleranceModelVersion} (Dinámico)</div>
            </div>

            <div className="p-3 bg-muted/10 border border-border/40 rounded-lg space-y-1">
              <div className="flex items-center gap-1 text-caption text-muted-foreground font-semibold">
                <Clock className="h-3.5 w-3.5 text-cyan-500" />
                <span>Fecha de Cálculo</span>
              </div>
              <div className="font-bold text-foreground text-caption truncate" title={calculationTimestamp}>
                {calculationTimestamp ? new Date(calculationTimestamp).toLocaleString() : "N/A"}
              </div>
            </div>
          </div>

          {/* Snapshot de Archivos de Entrada */}
          {filesSnapshot.length > 0 && (
            <div className="space-y-2 pt-1">
              <div className="text-caption font-bold text-muted-foreground uppercase tracking-wider flex items-center gap-1.5">
                <FileText className="h-3.5 w-3.5 text-primary" />
                <span>Archivos de Entrada Utilizados en la Validación Primaria</span>
              </div>
              <div className="border border-border/40 rounded-lg overflow-hidden">
                <table className="w-full text-caption text-left">
                  <thead className="bg-muted/30 border-b border-border/40 text-muted-foreground font-semibold">
                    <tr>
                      <th className="p-2.5">Tipo de Archivo</th>
                      <th className="p-2.5">Nombre Original</th>
                      <th className="p-2.5">Tamaño</th>
                      <th className="p-2.5">SHA-256 Checksum</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/20 bg-background/50">
                    {filesSnapshot.map((f: any, idx: number) => (
                      <tr key={idx} className="hover:bg-muted/10">
                        <td className="p-2.5 font-bold text-foreground">
                          {f.file_type}
                        </td>
                        <td className="p-2.5 font-medium text-foreground/80 max-w-[200px] truncate" title={f.file_name}>
                          {f.file_name}
                        </td>
                        <td className="p-2.5 font-mono text-muted-foreground">
                          {f.file_size_bytes ? `${(f.file_size_bytes / 1024).toFixed(1)} KB` : "N/A"}
                        </td>
                        <td className="p-2.5 font-mono text-caption text-muted-foreground select-all max-w-[220px] truncate" title={f.sha256_checksum}>
                          {f.sha256_checksum ? `${f.sha256_checksum.slice(0, 16)}...` : "Calculado en ejecución"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
