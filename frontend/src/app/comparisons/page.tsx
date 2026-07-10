import type { Metadata } from "next";
import { MainLayout } from "@/components/layout/MainLayout";
import { ComparisonHeader } from "@/components/comparison/ComparisonHeader";
import { ComparisonTable } from "@/components/comparison/ComparisonTable";

export const metadata: Metadata = {
  title: "Histórico Comparaciones",
  description: "Ver todas las comparaciones de prefacturas realizadas.",
};

export default function ComparisonsPage() {
  return (
    <MainLayout>
      <div className="space-y-6">
        <ComparisonHeader
          title="Histórico Comparaciones"
          subtitle="Listado de todas las comparaciones de prefacturas realizadas"
        />
        <div className="bg-card p-6 border border-border/50 rounded-xl shadow-xs animate-in fade-in duration-300">
          <ComparisonTable />
        </div>
      </div>
    </MainLayout>
  );
}
