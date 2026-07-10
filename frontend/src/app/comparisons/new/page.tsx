import type { Metadata } from "next";
import { MainLayout } from "@/components/layout/MainLayout";
import { ComparisonForm } from "@/components/comparison/form/ComparisonForm";

export const metadata: Metadata = {
  title: "Nueva Comparación",
  description: "Crear una nueva comparación de prefacturas.",
};

export default function NewComparisonPage() {
  return (
    <MainLayout>
      <div className="space-y-6 max-w-3xl mx-auto">
        <div className="select-none">
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Nueva Comparación
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Configurar y crear una nueva comparación de prefacturas
          </p>
        </div>
        <div className="animate-in fade-in duration-300">
          <ComparisonForm />
        </div>
      </div>
    </MainLayout>
  );
}
