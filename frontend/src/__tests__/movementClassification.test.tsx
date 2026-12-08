import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { Header } from "@/components/layout/Header";
import {
  MOVEMENT_PRESENTATION,
  resolveRowMovementType,
} from "@/lib/mappers/movementClassification";
import { ComparisonServiceCard } from "@/components/comparison/detail/ComparisonServiceCard";

let mockPathname = "/comparisons";

vi.mock("next/navigation", () => ({
  usePathname: () => mockPathname,
}));

describe("Header operational clarity & Phase D2 deferred compliance", () => {
  it("renders dynamic section title and honest workspace badge with zero fake identity or login UI", () => {
    mockPathname = "/comparisons/123";
    render(<Header />);

    expect(screen.getByText("Detalle de Conciliación")).toBeInTheDocument();
    expect(screen.getByText("Entorno de Auditoría Local")).toBeInTheDocument();
    expect(screen.queryByText(/Juan Castro/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Iniciar sesión/i)).not.toBeInTheDocument();
  });
});

describe("Canonical backend movement classification & ComparisonServiceCard", () => {
  it("maps PARTIAL_PERIOD and NO_EVENT labels cleanly without frontend inference", () => {
    expect(MOVEMENT_PRESENTATION.PARTIAL_PERIOD.label).toBe("Continuación de período parcial");
    expect(MOVEMENT_PRESENTATION.NO_EVENT.label).toBe("Sin novedad");
    expect(
      resolveRowMovementType(
        { marquilla: "01FS37S01", tipo_novedad: "PARTIAL_PERIOD" },
        "PREV",
        "ACTIVACION"
      )
    ).toBe("PARTIAL_PERIOD");
  });

  it("renders FIBRA OPTICA PARTIAL_PERIOD row with 'Continuación de período parcial' rather than hardcoded 'Activación'", () => {
    const val = {
      contraprestacion: 1000000,
      r55: 18333.33,
      diferencia: 233036.01,
      resultado_final: 233036.01,
      status: "PASS",
      marzo: {
        activaciones: [
          {
            marquilla: "01FS37S01",
            dia: 12,
            valor: 233036.01,
            tipo_novedad: "PARTIAL_PERIOD",
          },
        ],
        cancelaciones: [],
        neto: 233036.01,
      },
      abril: {
        activaciones: [],
        cancelaciones: [],
        neto: 0,
      },
      movements_evidence: {
        records: [
          {
            marquilla: "01FS37S01",
            mes_periodo: "PREV",
            tipo_novedad: "PARTIAL_PERIOD",
          },
        ],
      },
    };

    render(
      <ComparisonServiceCard
        infra="FIBRA OPTICA"
        val={val}
        monthPrevious="2026-07-01"
        monthCurrent="2026-08-01"
        showAuditRulesMode={false}
      />
    );

    // Expand service card & movements breakdown
    fireEvent.click(screen.getByRole("button", { name: /Ver panel del servicio/i }));
    const movementsToggle = screen.getByRole("button", {
      name: /Ver detalle de movimientos/i,
    });
    fireEvent.click(movementsToggle);

    expect(screen.getByText("Continuación de período parcial")).toBeInTheDocument();
  });
});
