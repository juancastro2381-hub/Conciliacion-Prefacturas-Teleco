import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { ComparisonDetailFiles } from "@/components/comparison/detail/ComparisonDetailFiles";
import { ComparisonStatus, Provider, type Comparison } from "@/types/comparison";
import { ComparisonService } from "@/lib/services/comparison.service";
import { notify } from "@/lib/services/notify";

vi.mock("@/lib/services/comparison.service", () => ({
  ComparisonService: {
    uploadFile: vi.fn(),
  },
}));

vi.mock("@/lib/services/notify", () => ({
  notify: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe("ComparisonDetailFiles provider context & validation error feedback", () => {
  const baseComparison: Comparison = {
    id: "comp-123",
    name: "C&W Marzo - Abril 2026",
    provider: Provider.CW,
    month_previous: "2026-03-01",
    month_current: "2026-04-01",
    status: ComparisonStatus.BORRADOR,
    version: 1,
    is_deleted: false,
    deleted_at: null,
    completed_at: null,
    execution_time_seconds: null,
    created_at: "2026-04-05T10:00:00Z",
    updated_at: "2026-04-05T10:00:00Z",
    uploaded_files: [],
  };

  it("displays unified 'C&W' provider label and exact expected period banner", () => {
    render(<ComparisonDetailFiles comparison={baseComparison} onUploadSuccess={vi.fn()} />);

    expect(screen.getByText("C&W")).toBeInTheDocument();
    expect(screen.getByText(/Prefactura Mes Anterior \(Marzo 2026\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Prefactura Mes Actual \(Abril 2026\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Backup JD Novedades \(Abril 2026\)/i)).toBeInTheDocument();
  });

  it("surfaces structured backend detail.message cleanly when upload validation returns 422", async () => {
    vi.mocked(ComparisonService.uploadFile).mockRejectedValueOnce({
      status: 422,
      detail: {
        error_code: "PROVIDER_MISMATCH",
        message: "El archivo corresponde al proveedor 'Claro Fijo', pero la comparación es de 'C&W'.",
      },
    });

    const { container } = render(
      <ComparisonDetailFiles comparison={baseComparison} onUploadSuccess={vi.fn()} />
    );

    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    expect(fileInput).not.toBeNull();
    const badFile = new File([new Uint8Array([80, 75, 3, 4])], "claro.xlsx", {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });

    fireEvent.change(fileInput, { target: { files: [badFile] } });

    await waitFor(() => {
      expect(notify.error).toHaveBeenCalledWith(
        "El archivo corresponde al proveedor 'Claro Fijo', pero la comparación es de 'C&W'."
      );
    });
  });
});
