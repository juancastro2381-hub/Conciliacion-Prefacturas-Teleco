import Link from "next/link";
import { RefreshCw } from "lucide-react";
import { ROUTES } from "@/lib/constants/routes";
import { Button } from "@/components/ui/button";

interface FormActionsProps {
  isPending: boolean;
  submitLabel?: string;
  cancelHref?: string;
}

export function FormActions({
  isPending,
  submitLabel = "Crear Comparación",
  cancelHref = ROUTES.COMPARISONS.LIST,
}: FormActionsProps) {
  return (
    <div className="flex flex-col sm:flex-row justify-end items-stretch sm:items-center gap-3 border-t border-border/50 pt-6 mt-6 select-none">
      {/* Cancel Button */}
      <Button
        variant="outline"
        render={<Link href={cancelHref} />}
        disabled={isPending}
        className="focus-visible:ring-1 focus-visible:ring-ring order-2 sm:order-1"
      >
        Cancelar
      </Button>

      {/* Submit Button */}
      <Button
        type="submit"
        disabled={isPending}
        className="shadow-sm focus-visible:ring-1 focus-visible:ring-ring hover:scale-[1.01] transition-transform gap-2 order-1 sm:order-2"
      >
        {isPending && <RefreshCw className="h-4 w-4 animate-spin" />}
        {isPending ? "Procesando..." : submitLabel}
      </Button>
    </div>
  );
}
