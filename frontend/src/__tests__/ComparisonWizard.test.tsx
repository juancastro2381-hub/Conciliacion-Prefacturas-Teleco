import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { useForm } from "react-hook-form";
import { ComparisonForm } from "@/components/comparison/form/ComparisonForm";
import { MonthSelector } from "@/components/comparison/form/MonthSelector";
import { ApiClientError } from "@/lib/api/client";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";
import { ComparisonStatus, Provider } from "@/types/comparison";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
  }),
}));

vi.mock("@/lib/services/comparison.service", () => ({
  ComparisonService: {
    createComparison: vi.fn(),
  },
}));

vi.mock("@/lib/services/notify", () => ({
  notify: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

function installJsdomBaseUiShims() {
  if (!window.ResizeObserver) {
    window.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }
  if (!Element.prototype.scrollIntoView) {
    Element.prototype.scrollIntoView = vi.fn();
  }
  if (!HTMLElement.prototype.hasPointerCapture) {
    HTMLElement.prototype.hasPointerCapture = () => false;
  }
  if (!HTMLElement.prototype.setPointerCapture) {
    HTMLElement.prototype.setPointerCapture = () => {};
  }
  if (!HTMLElement.prototype.releasePointerCapture) {
    HTMLElement.prototype.releasePointerCapture = () => {};
  }
}

async function selectBaseUiOption(triggerEl: HTMLElement, optionLabel: string) {
  fireEvent.pointerDown(triggerEl);
  fireEvent.click(triggerEl);
  const options = await screen.findAllByRole("option", { name: optionLabel });
  const targetOption = options[options.length - 1];
  fireEvent.pointerDown(targetOption);
  fireEvent.click(targetOption);
  await waitFor(() => {
    expect(triggerEl).toHaveAttribute("aria-expanded", "false");
  });
}

async function fillStep1AndAdvance(name: string, providerLabel: string) {
  const nameInput = screen.getByLabelText(/Nombre del Proceso de Conciliación/i);
  fireEvent.change(nameInput, { target: { value: name } });

  const providerTrigger = screen.getByRole("combobox", {
    name: /Proveedor de Telecomunicaciones/i,
  });
  await selectBaseUiOption(providerTrigger, providerLabel);

  const nextButton = screen.getByRole("button", { name: /Siguiente/i });
  expect(nextButton).toHaveAttribute("type", "button");
  fireEvent.click(nextButton);

  await screen.findByText(/Paso 2: Período a Auditar/i);
}

describe("UAT-OBS-01 & UAT-OBS-02 — MonthSelector & ComparisonForm Wizard", () => {
  let consoleErrorSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    installJsdomBaseUiShims();
    vi.clearAllMocks();
    consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    const baseUiUncontrolledErrors = consoleErrorSpy.mock.calls.filter((args: unknown[]) =>
      args.some((arg) =>
        String(arg).includes("changing the uncontrolled value state")
      )
    );
    expect(baseUiUncontrolledErrors).toHaveLength(0);
    consoleErrorSpy.mockRestore();
  });

  it("MonthSelector initializes controlled state cleanly and preserves year draft before month selection", async () => {
    const onValueChangeSpy = vi.fn();
    const refDate = new Date(2026, 11, 8); // 2026-12-08

    function Harness() {
      const { control, watch } = useForm<{ month_current: string }>({
        defaultValues: { month_current: "" },
      });
      const val = watch("month_current");
      return (
        <div>
          <MonthSelector
            control={control}
            name="month_current"
            label="Mes Actual a Auditar"
            required
            referenceDate={refDate}
            onValueChange={onValueChangeSpy}
          />
          <span data-testid="watched-value">{val || "EMPTY"}</span>
        </div>
      );
    }

    render(<Harness />);

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });

    await selectBaseUiOption(yearTrigger, "2026");
    // Selecting year alone must not emit an artificial default month yet
    expect(onValueChangeSpy).not.toHaveBeenCalled();
    expect(screen.getByTestId("watched-value")).toHaveTextContent("EMPTY");

    await selectBaseUiOption(monthTrigger, "Abril");
    expect(onValueChangeSpy).toHaveBeenCalledWith("2026-04-01");
  });

  it("Sequence A: Select year 2026 then Abril derives Marzo 2026 with zero validation alerts", async () => {
    render(<ComparisonForm />);
    await fillStep1AndAdvance("UAT UFINET Marzo - Abril 2026", "Ufinet");

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });

    await selectBaseUiOption(yearTrigger, "2026");
    await selectBaseUiOption(monthTrigger, "Abril");

    await waitFor(() => {
      expect(screen.getByText("2026-03-01")).toBeInTheDocument();
    });
    expect(screen.getByText("Marzo 2026")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("Sequence B: Select year 2026 then Enero derives Diciembre 2025 with annual crossover banner", async () => {
    render(<ComparisonForm />);
    await fillStep1AndAdvance("UAT Claro Fijo Dic 2025 - Ene 2026", "Claro Fijo");

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });

    await selectBaseUiOption(yearTrigger, "2026");
    await selectBaseUiOption(monthTrigger, "Enero");

    await waitFor(() => {
      expect(screen.getByText("2025-12-01")).toBeInTheDocument();
    });
    expect(screen.getByText("Diciembre 2025")).toBeInTheDocument();
    expect(
      screen.getByText(/Cruce de Vigencia Anual Detectado \(Diciembre → Enero\)/i)
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("Sequence C: Changing between valid months and clearing prior period validation alert synchronously", async () => {
    render(<ComparisonForm />);
    await fillStep1AndAdvance("Validación Período Cambio Mes", "Claro Fijo");

    // Attempt clicking Siguiente before selecting any month -> triggers validation alert
    fireEvent.click(screen.getByRole("button", { name: /Siguiente/i }));
    await waitFor(() => {
      expect(screen.getAllByRole("alert").length).toBeGreaterThan(0);
    });
    expect(notify.error).toHaveBeenCalled();

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });

    // Pick 2026 then Abril -> clears all stale validation alerts immediately
    await selectBaseUiOption(yearTrigger, "2026");
    await selectBaseUiOption(monthTrigger, "Abril");

    await waitFor(() => {
      expect(screen.getByText("2026-03-01")).toBeInTheDocument();
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    });

    // Change valid month Abril -> Enero -> derives 2025-12-01 cleanly
    await selectBaseUiOption(monthTrigger, "Enero");
    await waitFor(() => {
      expect(screen.getByText("2025-12-01")).toBeInTheDocument();
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();

    // Change valid year 2026 -> 2025 cleanly -> derives 2024-12-01
    await selectBaseUiOption(yearTrigger, "2025");
    await waitFor(() => {
      expect(screen.getByText("2024-12-01")).toBeInTheDocument();
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("Sequences D, E & F: Step navigation never submits draft; editing on Step 2 then submitting Step 3 creates exactly one draft", async () => {
    let resolveCreate: ((val: any) => void) | undefined;
    vi.mocked(ComparisonService.createComparison).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveCreate = resolve;
        })
    );

    const { container } = render(<ComparisonForm />);

    // Sequence D: Step 1 -> Step 2 -> Step 3 with zero API submissions
    await fillStep1AndAdvance("Wizard Claro Validación", "Claro Fijo");

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });
    await selectBaseUiOption(yearTrigger, "2026");
    await selectBaseUiOption(monthTrigger, "Abril");

    await waitFor(() => {
      expect(screen.getByText("2026-03-01")).toBeInTheDocument();
    });

    // Explicit guard against accidental form submit on Step 2
    const form = container.querySelector("form")!;
    fireEvent.submit(form);
    expect(ComparisonService.createComparison).not.toHaveBeenCalled();

    const step2NextBtn = screen.getByRole("button", { name: /Siguiente/i });
    expect(step2NextBtn).toHaveAttribute("type", "button");
    fireEvent.click(step2NextBtn);

    await screen.findByText(/Paso 3: Verificar y Confirmar/i);
    expect(screen.getByText("Paso 3 de 3")).toBeInTheDocument();
    expect(ComparisonService.createComparison).not.toHaveBeenCalled();

    // Sequence E: Return to Step 2, change Abril -> Enero, advance to Step 3 -> still 0 drafts created
    fireEvent.click(screen.getByRole("button", { name: /Atrás/i }));
    await screen.findByText(/Paso 2: Período a Auditar/i);

    const step2MonthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });
    await selectBaseUiOption(step2MonthTrigger, "Enero");

    await waitFor(() => {
      expect(screen.getByText("2025-12-01")).toBeInTheDocument();
    });

    const step2NextBtnAgain = screen.getByRole("button", { name: /Siguiente/i });
    expect(step2NextBtnAgain).toHaveAttribute("type", "button");
    fireEvent.click(step2NextBtnAgain);

    await screen.findByText(/Paso 3: Verificar y Confirmar/i);
    expect(screen.getByText("Diciembre 2025")).toBeInTheDocument();
    expect(screen.getByText("Enero 2026")).toBeInTheDocument();
    expect(ComparisonService.createComparison).not.toHaveBeenCalled();

    // Sequence F: Submit exclusively via Step 3 button + double-submit guard
    const submitBtn = screen.getByRole("button", { name: /Crear Comparación/i });
    expect(submitBtn).toHaveAttribute("type", "submit");
    fireEvent.click(submitBtn);
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(ComparisonService.createComparison).toHaveBeenCalledTimes(1);
    });
    expect(ComparisonService.createComparison).toHaveBeenCalledWith({
      name: "Wizard Claro Validación",
      provider: Provider.CLARO_FIJO,
      month_previous: "2025-12-01",
      month_current: "2026-01-01",
    });

    resolveCreate?.({
      id: "draft-uuid-001",
      name: "Wizard Claro Validación",
      provider: Provider.CLARO_FIJO,
      month_previous: "2025-12-01",
      month_current: "2026-01-01",
      status: ComparisonStatus.BORRADOR,
      version: 1,
      is_deleted: false,
      deleted_at: null,
      completed_at: null,
      execution_time_seconds: null,
      created_at: "2026-12-08T19:45:00Z",
      updated_at: "2026-12-08T19:45:00Z",
      uploaded_files: [],
    });

    await waitFor(() => {
      expect(pushMock).toHaveBeenCalledWith("/comparisons/draft-uuid-001");
    });
  });

  it("HTTP 409 conflict displays structured message, existing status, and direct link instead of generic failure", async () => {
    vi.mocked(ComparisonService.createComparison).mockRejectedValueOnce(
      new ApiClientError(
        409,
        "Ya existe una comparación activa para MOVISTAR_FIJO en el período 2026-01 → 2026-02 (ID: 770b2a02-42dc-4e11-ad5f-605576751557, estado: COMPLETADA).",
        "DUPLICATE_ACTIVE_COMPARISON",
        {
          error_code: "DUPLICATE_ACTIVE_COMPARISON",
          existing_comparison_id: "770b2a02-42dc-4e11-ad5f-605576751557",
          existing_name: "Comparación Movistar Enero - Febrero 2026",
          existing_status: "COMPLETADA",
          provider: "MOVISTAR_FIJO",
          month_previous: "2026-01-01",
          month_current: "2026-02-01",
        }
      )
    );

    render(<ComparisonForm />);
    await fillStep1AndAdvance("Movistar Ene - Feb 2026", "Movistar Fijo");

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });
    await selectBaseUiOption(yearTrigger, "2026");
    await selectBaseUiOption(monthTrigger, "Febrero");

    await waitFor(() => {
      expect(screen.getByText("2026-01-01")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Siguiente/i }));
    await screen.findByText(/Paso 3: Verificar y Confirmar/i);

    fireEvent.click(screen.getByRole("button", { name: /Crear Comparación/i }));

    const conflictBox = await screen.findByTestId("duplicate-conflict-alert");
    expect(conflictBox).toHaveTextContent(/Comparación Movistar Enero - Febrero 2026/i);
    expect(conflictBox).toHaveTextContent(/COMPLETADA/i);
    const link = screen.getByRole("link", { name: /Ver comparación existente/i });
    expect(link).toHaveAttribute(
      "href",
      "/comparisons/770b2a02-42dc-4e11-ad5f-605576751557"
    );
    expect(pushMock).not.toHaveBeenCalled();
  });

  it("HTTP 500 displays sanitized backend message instead of opaque network error", async () => {
    vi.mocked(ComparisonService.createComparison).mockRejectedValueOnce(
      new ApiClientError(500, "Error interno del servidor.", "INTERNAL_SERVER_ERROR")
    );

    render(<ComparisonForm />);
    await fillStep1AndAdvance("Ufinet Fallo Controlado", "Ufinet");

    const yearTrigger = screen.getByRole("combobox", {
      name: /Seleccionar año para Mes Actual a Auditar/i,
    });
    const monthTrigger = screen.getByRole("combobox", {
      name: /Seleccionar mes para Mes Actual a Auditar/i,
    });
    await selectBaseUiOption(yearTrigger, "2026");
    await selectBaseUiOption(monthTrigger, "Marzo");

    await waitFor(() => {
      expect(screen.getByText("2026-02-01")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Siguiente/i }));
    await screen.findByText(/Paso 3: Verificar y Confirmar/i);

    fireEvent.click(screen.getByRole("button", { name: /Crear Comparación/i }));

    const errAlert = await screen.findByTestId("submit-error-alert");
    expect(errAlert).toHaveTextContent("Error interno del servidor.");
    expect(notify.error).toHaveBeenCalledWith("Error interno del servidor.");
  });
});
