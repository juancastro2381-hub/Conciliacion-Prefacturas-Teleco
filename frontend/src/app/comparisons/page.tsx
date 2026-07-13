"use client";

import { Suspense } from "react";
import { MainLayout } from "@/components/layout/MainLayout";
import { ComparisonTable } from "@/components/comparison/ComparisonTable";
import { EnterprisePageHeader } from "@/components/ui/enterprise/EnterprisePageHeader";
import { EnterpriseCard } from "@/components/ui/enterprise/EnterpriseCard";
import { useRouter } from "next/navigation";
import { PlusCircle, Loader2 } from "lucide-react";

export default function ComparisonsPage() {
  const router = useRouter();

  return (
    <MainLayout>
      <div className="space-y-6 max-w-6xl mx-auto animate-in fade-in duration-300">
        {/* Encabezado Corporativo */}
        <EnterprisePageHeader
          title="Histórico de Conciliaciones"
          description="Consulte, filtre y gestione todos los procesos de comparación de prefacturas ejecutados en el sistema."
          breadcrumbs={[{ label: "Comparaciones", href: "/comparisons" }, { label: "Historial" }]}
          actions={
            <button
              onClick={() => router.push("/comparisons/new")}
              className="flex items-center gap-2 bg-primary hover:bg-primary/90 text-primary-foreground font-semibold px-4 py-2.5 rounded-lg shadow-xs transition-all hover:scale-[1.01] active:scale-[0.99] text-xs"
            >
              <PlusCircle className="h-4 w-4" />
              Nueva Comparación
            </button>
          }
        />

        {/* Card Contenedora con Tabla de Datos */}
        <EnterpriseCard>
          <div className="space-y-4">
            <Suspense 
              fallback={
                <div className="p-12 flex flex-col items-center justify-center text-muted-foreground select-none">
                  <Loader2 className="h-8 w-8 text-primary animate-spin mb-3" />
                  <p className="font-bold text-foreground text-xs">Cargando histórico...</p>
                </div>
              }
            >
              <ComparisonTable />
            </Suspense>
          </div>
        </EnterpriseCard>
      </div>
    </MainLayout>
  );
}
