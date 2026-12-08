"use client";

import { useEffect, useState, useMemo } from "react";
import { 
  Plus, 
  Trash2, 
  Edit3, 
  Settings, 
  X,
  Loader2,
  ChevronDown,
  ChevronUp,
  Calendar
} from "lucide-react";

import { apiGet, apiPost, apiDelete } from "@/lib/api/client";
import { PROVIDERS } from "@/lib/constants/providers";
import { getProviderLabel as resolveProviderLabel } from "@/lib/formatters";
import { MainLayout } from "@/components/layout/MainLayout";
import { EnterprisePageHeader } from "@/components/ui/enterprise/EnterprisePageHeader";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { EnterpriseBadge } from "@/components/ui/enterprise/EnterpriseBadge";
import { EnterpriseAlert } from "@/components/ui/enterprise/EnterpriseAlert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

// Tipado de la configuración tarifaria anual
interface AnnualTariffConfig {
  id: string;
  provider: string;
  year: number;
  annual_adjustment_rate: number;
  effective_from: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export default function AnnualTariffConfigsPage() {
  const [configs, setConfigs] = useState<AnnualTariffConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // Estados para creación/edición
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  
  // Campos del formulario
  const [provider, setProvider] = useState("CLARO_FIJO");
  const [year, setYear] = useState<number>(new Date().getFullYear());
  const [ratePercent, setRatePercent] = useState<string>("5.10"); // Se muestra en % al usuario (ej: 5.10)
  const [effectiveFrom, setEffectiveFrom] = useState(new Date().toISOString().split("T")[0]);
  const [description, setDescription] = useState("");

  // Estado para expandir/colapsar años y confirmación de eliminación
  const [expandedYears, setExpandedYears] = useState<Record<number, boolean>>({});
  const [deleteTarget, setDeleteTarget] = useState<AnnualTariffConfig | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadConfigs = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await apiGet<AnnualTariffConfig[]>("/api/v1/annual-tariff-configs");
      setConfigs(data);
    } catch (err: any) {
      console.error(err);
      setError("No se pudieron cargar las configuraciones de tarifas anuales. Verifique la conexión.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConfigs();
  }, []);

  // Agrupar configuraciones por año de forma memoizada
  const groupedConfigs = useMemo(() => {
    const groups: Record<number, AnnualTariffConfig[]> = {};
    configs.forEach((cfg) => {
      if (!groups[cfg.year]) {
        groups[cfg.year] = [];
      }
      groups[cfg.year].push(cfg);
    });
    
    return Object.entries(groups)
      .map(([yearStr, list]) => ({
        year: parseInt(yearStr, 10),
        list: list.sort((a, b) => a.provider.localeCompare(b.provider))
      }))
      .sort((a, b) => b.year - a.year);
  }, [configs]);



  const toggleYear = (yr: number) => {
    setExpandedYears((prev) => ({
      ...prev,
      [yr]: !prev[yr]
    }));
  };

  const handleOpenCreateModal = () => {
    setIsEditing(false);
    setEditingId(null);
    setProvider("CLARO_FIJO");
    setYear(new Date().getFullYear());
    setRatePercent("5.10");
    setEffectiveFrom(new Date().toISOString().split("T")[0]);
    setDescription("");
    setIsModalOpen(true);
  };

  const handleOpenEditModal = (config: AnnualTariffConfig) => {
    setIsEditing(true);
    setEditingId(config.id);
    setProvider(config.provider);
    setYear(config.year);
    setRatePercent((config.annual_adjustment_rate * 100).toFixed(2));
    setEffectiveFrom(config.effective_from);
    setDescription(config.description || "");
    setIsModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    const rateDecimal = parseFloat(ratePercent) / 100.0;
    if (isNaN(rateDecimal) || rateDecimal < 0 || rateDecimal > 1.0) {
      setError("La tasa de ajuste debe ser un porcentaje válido entre 0% y 100%.");
      setSubmitting(false);
      return;
    }

    const payload = {
      provider,
      year: parseInt(year.toString(), 10),
      annual_adjustment_rate: rateDecimal,
      effective_from: effectiveFrom,
      description: description.trim() || undefined
    };

    try {
      if (isEditing && editingId) {
        const updatePayload = {
          annual_adjustment_rate: rateDecimal,
          effective_from: effectiveFrom,
          description: payload.description
        };
        const backendUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
        const response = await fetch(`${backendUrl}/api/v1/annual-tariff-configs/${editingId}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(updatePayload),
        });
        if (!response.ok) {
          const errBody = await response.json();
          throw new Error(errBody.detail || "Error al actualizar.");
        }
      } else {
        await apiPost<AnnualTariffConfig>("/api/v1/annual-tariff-configs", payload);
      }
      setIsModalOpen(false);
      loadConfigs();
    } catch (err: any) {
      console.error(err);
      setError(err.message || "Ocurrió un error al guardar la configuración tarifaria.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      setDeleting(true);
      await apiDelete(`/api/v1/annual-tariff-configs/${deleteTarget.id}`);
      setDeleteTarget(null);
      loadConfigs();
    } catch (err: any) {
      console.error(err);
      const detail = err?.detail ?? err?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : typeof detail?.message === "string"
          ? detail.message
          : "No se pudo eliminar el registro. Intente nuevamente."
      );
    } finally {
      setDeleting(false);
    }
  };

  const getProviderLabel = (value: string) => resolveProviderLabel(value);

  return (
    <MainLayout>
      <div className="space-y-6 max-w-6xl mx-auto animate-in fade-in duration-300 text-body">
        {/* Cabecera Corporativa */}
        <EnterprisePageHeader
          title="Ajustes Tarifarios Anuales"
          description="Establezca y digitalice las tasas de reajuste anual por cambio de vigencia tarifaria (Diciembre → Enero) para cada operador."
          breadcrumbs={[{ label: "Configuración" }, { label: "Tasas Anuales" }]}
          actions={
            <button
              onClick={handleOpenCreateModal}
              className="flex items-center gap-2 bg-primary hover:bg-primary/95 text-primary-foreground font-bold px-4 py-2.5 rounded-lg shadow-2xs transition-all hover:scale-[1.01] active:scale-[0.99] text-body-sm"
            >
              <Plus className="h-4 w-4" />
              Nuevo Ajuste Tarifario
            </button>
          }
        />

        {/* Alerta Informativa del Design System */}
        <EnterpriseAlert
          type="info"
          title="Regla de Cambio de Vigencia (RN-09)"
          description="Estas tasas paramétricas permiten al motor de conciliación reconocer los aumentos contractuales legítimos. Si una diferencia tarifaria coincide con la tasa configurada aquí, el motor la validará como PASS de forma automática sin reportar discrepancias."
        />

        {/* Mensaje de Error */}
        {error && (
          <div className="bg-destructive/10 border border-destructive/20 text-destructive text-body-sm p-4 rounded-xl flex justify-between items-center shadow-xs">
            <p className="font-semibold">{error}</p>
            <button onClick={() => setError(null)} className="hover:bg-destructive/10 p-1.5 rounded-lg">
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Contenedor Principal (Organización en Cajas por Año) */}
        <div className="space-y-6">
          {loading ? (
            <EnterpriseCard>
              <div className="p-12 flex flex-col items-center justify-center text-muted-foreground select-none">
                <Loader2 className="h-8 w-8 text-primary animate-spin mb-3" />
                <p className="font-bold text-foreground text-body-sm">Cargando configuraciones tarifarias...</p>
              </div>
            </EnterpriseCard>
          ) : groupedConfigs.length === 0 ? (
            <EnterpriseCard>
              <div className="p-16 flex flex-col items-center justify-center text-center select-none">
                <div className="w-14 h-14 bg-primary/[0.04] border border-primary/10 rounded-full flex items-center justify-center text-primary text-xl mb-4">
                  ⚙️
                </div>
                <h3 className="text-h3 font-bold text-foreground">No hay ajustes configurados</h3>
                <p className="text-body-sm text-muted-foreground mt-1 max-w-[340px] leading-relaxed">
                  Digitalice el primer ajuste tarifario para que el sistema reconozca la variación tarifaria de inicio de año.
                </p>
                <button
                  onClick={handleOpenCreateModal}
                  className="mt-4 bg-muted hover:bg-muted/80 text-foreground font-bold px-4 py-2 rounded-lg border border-border text-body-sm shadow-xs transition-all"
                >
                  Configurar Ajuste
                </button>
              </div>
            </EnterpriseCard>
          ) : (
            groupedConfigs.map((group) => {
              const isExpanded = !!expandedYears[group.year];
              return (
                <div
                  key={group.year}
                  className="bg-card border border-border/80 rounded-xl overflow-hidden shadow-2xs hover:shadow-xs transition-all duration-200"
                >
                  {/* Cabecera de la Caja (Year Header) */}
                  <div
                    onClick={() => toggleYear(group.year)}
                    className="px-5 py-4 flex items-center justify-between cursor-pointer hover:bg-muted/20 select-none bg-muted/10 transition-colors border-b border-border/40"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-lg bg-primary/[0.04] border border-primary/10 flex items-center justify-center text-primary shrink-0">
                        <Calendar className="h-4.5 w-4.5" />
                      </div>
                      <div>
                        <h3 className="text-body font-black text-foreground">
                          Vigencia Anual {group.year}
                        </h3>
                        <p className="text-caption text-muted-foreground font-semibold leading-none mt-0.5">
                          {group.list.length} {group.list.length === 1 ? "operador configurado" : "operadores configurados"}
                        </p>
                      </div>
                    </div>
                    <div>
                      {isExpanded ? (
                        <ChevronUp className="h-5 w-5 text-muted-foreground" />
                      ) : (
                        <ChevronDown className="h-5 w-5 text-muted-foreground" />
                      )}
                    </div>
                  </div>

                  {/* Cuerpo de la Caja (Tabla de Ajustes) */}
                  {isExpanded && (
                    <div className="overflow-x-auto animate-in fade-in duration-200">
                      <table className="w-full text-left border-collapse text-body-sm">
                        <thead>
                          <tr className="border-b border-border/60 text-muted-foreground font-bold bg-muted/5">
                            <th className="py-3 px-5">Proveedor</th>
                            <th className="py-3 px-5">Tasa de Ajuste</th>
                            <th className="py-3 px-5">Fecha Inicio</th>
                            <th className="py-3 px-5">Descripción / Motivo</th>
                            <th className="py-3 px-5 text-right">Acciones</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border/40">
                          {group.list.map((config) => (
                            <tr key={config.id} className="hover:bg-muted/10 transition-colors">
                              <td className="py-3.5 px-5 font-bold text-foreground">
                                {getProviderLabel(config.provider)}
                              </td>
                              <td className="py-3.5 px-5 font-mono font-bold text-emerald-600">
                                {(config.annual_adjustment_rate * 100).toFixed(2)}%
                              </td>
                              <td className="py-3.5 px-5 text-muted-foreground font-mono font-medium">
                                {config.effective_from}
                              </td>
                              <td className="py-3.5 px-5 text-muted-foreground max-w-xs truncate font-medium">
                                {config.description || "-"}
                              </td>
                              <td className="py-3.5 px-5 text-right">
                                <div className="flex justify-end gap-2">
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      handleOpenEditModal(config);
                                    }}
                                    title="Editar Ajuste"
                                    className="p-1.5 hover:bg-muted text-muted-foreground hover:text-foreground rounded-lg transition-colors border border-transparent hover:border-border"
                                  >
                                    <Edit3 className="h-3.5 w-3.5" />
                                  </button>
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setDeleteTarget(config);
                                    }}
                                    title="Eliminar Ajuste"
                                    className="p-1.5 hover:bg-destructive/10 text-muted-foreground hover:text-destructive rounded-lg transition-colors border border-transparent hover:border-destructive/20"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" />
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Modal de Creación / Edición */}
        {isModalOpen && (
          <div className="fixed inset-0 bg-background/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 select-none">
            <div className="bg-card border border-border/80 rounded-xl shadow-lg w-full max-w-md overflow-hidden flex flex-col animate-in fade-in duration-200 text-body">
              <div className="px-6 py-4 border-b border-border/60 flex justify-between items-center bg-muted/30">
                <h2 className="font-bold text-h3 text-foreground flex items-center gap-2 uppercase tracking-wider">
                  <Settings className="h-4 w-4 text-primary" />
                  {isEditing ? "Editar Ajuste Anual" : "Nuevo Ajuste Anual"}
                </h2>
                <button 
                  onClick={() => setIsModalOpen(false)} 
                  className="hover:bg-muted p-1.5 rounded-lg text-muted-foreground hover:text-foreground transition-colors"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <form onSubmit={handleSubmit} className="p-6 space-y-4">
                {/* Proveedor */}
                <div className="space-y-1.5">
                  <label className="font-bold text-muted-foreground">Proveedor</label>
                  <select
                    disabled={isEditing}
                    value={provider}
                    onChange={(e) => setProvider(e.target.value)}
                    className="w-full bg-background border border-border rounded-lg px-3 py-2 text-foreground focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50 text-body text-body-sm font-semibold"
                  >
                    {PROVIDERS.map((p) => (
                      <option key={p.value} value={p.value}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Año y Tasa */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <label className="font-bold text-muted-foreground">Año de Vigencia</label>
                    <input
                      type="number"
                      disabled={isEditing}
                      min={2000}
                      max={2100}
                      value={year}
                      onChange={(e) => setYear(parseInt(e.target.value, 10))}
                      className="w-full bg-background border border-border rounded-lg px-3 py-2 text-foreground focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50 font-mono text-body text-body-sm font-semibold"
                      required
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="font-bold text-muted-foreground">Tasa de Ajuste (%)</label>
                    <div className="relative">
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        max="100"
                        placeholder="5.10"
                        value={ratePercent}
                        onChange={(e) => setRatePercent(e.target.value)}
                        className="w-full bg-background border border-border rounded-lg pl-3 pr-7 py-2 text-foreground focus:outline-none focus:ring-1 focus:ring-primary font-mono text-body text-body-sm font-semibold"
                        required
                      />
                      <span className="absolute right-3 top-2 text-muted-foreground/60 font-bold">%</span>
                    </div>
                  </div>
                </div>

                {/* Fecha de Vigencia */}
                <div className="space-y-1.5">
                  <label className="font-bold text-muted-foreground">Entrada en Vigencia</label>
                  <input
                    type="date"
                    value={effectiveFrom}
                    onChange={(e) => setEffectiveFrom(e.target.value)}
                    className="w-full bg-background border border-border rounded-lg px-3 py-2 text-foreground focus:outline-none focus:ring-1 focus:ring-primary font-mono text-body text-body-sm font-semibold"
                    required
                  />
                </div>

                {/* Descripción */}
                <div className="space-y-1.5">
                  <label className="font-bold text-muted-foreground">Descripción / Motivo</label>
                  <textarea
                    placeholder="Ejemplo: Reajuste anual por IPC Colombia 2026 del 5.10%"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    className="w-full bg-background border border-border rounded-lg px-3 py-2 text-foreground focus:outline-none focus:ring-1 focus:ring-primary min-h-[60px] text-body text-body-sm font-medium"
                    maxLength={255}
                  />
                </div>

                {/* Acciones */}
                <div className="flex justify-end gap-3 pt-3 border-t border-border/60">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="px-4 py-2 border border-border hover:bg-muted text-foreground font-bold rounded-lg transition-colors text-body-sm"
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="px-4 py-2 bg-primary hover:bg-primary/95 text-primary-foreground font-bold rounded-lg flex items-center gap-1.5 transition-colors disabled:opacity-50 text-body-sm shadow-2xs"
                  >
                    {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                    Guardar
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
        {/* Modal de Confirmación de Eliminación */}
        <Dialog open={deleteTarget !== null} onOpenChange={(open) => !deleting && !open && setDeleteTarget(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>¿Eliminar configuración de vigencia anual?</DialogTitle>
              <DialogDescription>
                Esta acción afectará únicamente comparaciones futuras con cruce anual (Diciembre → Enero); los registros históricos cerrados permanecen inmutables.
              </DialogDescription>
            </DialogHeader>
            {deleteTarget && (
              <div className="rounded-lg border border-border/60 bg-muted/30 p-3 text-body-sm space-y-1">
                <p className="font-bold text-foreground">
                  {getProviderLabel(deleteTarget.provider)} — Vigencia {deleteTarget.year}
                </p>
                <p className="text-caption text-muted-foreground font-mono">
                  Tasa configurada: {(deleteTarget.annual_adjustment_rate * 100).toFixed(2)}%
                </p>
              </div>
            )}
            <DialogFooter className="gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setDeleteTarget(null)}
                disabled={deleting}
              >
                Cancelar
              </Button>
              <Button
                type="button"
                variant="destructive"
                onClick={handleConfirmDelete}
                disabled={deleting}
                className="gap-1.5"
              >
                {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                Eliminar Vigencia
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </MainLayout>
  );
}
