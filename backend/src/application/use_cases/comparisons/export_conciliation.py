"""
ExportConciliationUseCase — Generar el reporte Excel homologado con el Oracle.
"""
import io
import logging
from uuid import UUID
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from src.infrastructure.database.models.comparison_model import ComparisonModel

logger = logging.getLogger(__name__)

_SPANISH_MONTHS = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def _format_spanish_month(dt_val, fallback: str = "Desconocido") -> str:
    """Devuelve el nombre del mes en español a partir de una fecha o cadena ISO."""
    if dt_val is None:
        return fallback
    if hasattr(dt_val, "month"):
        return _SPANISH_MONTHS.get(int(dt_val.month), fallback)
    if isinstance(dt_val, str):
        try:
            month_num = int(dt_val.strip()[:7].split("-")[1])
            return _SPANISH_MONTHS.get(month_num, fallback)
        except (IndexError, ValueError):
            return fallback
    return fallback


def _sanitize_excel_text(value):
    """Neutraliza inyección de fórmulas Excel en celdas de texto no intencionales."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


class ExportConciliationUseCase:
    """Caso de uso para generar el archivo Excel oficial basado en los resultados del motor."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, comparison_id: UUID) -> tuple[io.BytesIO, str]:
        logger.info(f"ExportConciliationUseCase | Generating Excel for comparison_id={comparison_id}")

        # 1. Recuperar comparación de la base de datos (Single Source of Truth)
        comp_res = await self.session.execute(
            select(ComparisonModel).where(
                ComparisonModel.id == comparison_id,
                ComparisonModel.is_deleted.is_(False)
            )
        )
        comp = comp_res.scalar_one_or_none()
        if not comp:
            raise ValueError(f"Comparación {comparison_id} no encontrada o fue eliminada.")

        if not comp.results:
            raise ValueError("La comparación no cuenta con resultados calculados para exportar.")

        raw_results = comp.results or {}
        results = {
            k: v
            for k, v in raw_results.items()
            if not str(k).startswith("_") and isinstance(v, dict)
        }
        if not results:
            raise ValueError("La comparación no cuenta con resultados de servicios válidos para exportar.")

        # 2. Crear libro de Excel
        wb = Workbook()
        ws = wb.active

        # Asignar nombre de la hoja según el proveedor
        provider_sheet_names = {
            "CLARO_FIJO": "CLARO_FIJO",
            "CW": "C&W",
            "MOVISTAR_FIJO": "MOVISTAR_FIJO",
            "UFINET": "UFINET"
        }
        ws.title = provider_sheet_names.get(comp.provider, "CONCILIACION")

        # 3. Definir estilos
        font_title = Font(name="Calibri", size=14, bold=True, color="1F497D")
        font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        font_bold = Font(name="Calibri", size=11, bold=True)
        font_regular = Font(name="Calibri", size=11)
        font_mono = Font(name="Consolas", size=10)

        fill_header = PatternFill(fill_type="solid", start_color="1F497D", end_color="1F497D")
        fill_sub_header = PatternFill(fill_type="solid", start_color="D9E1F2", end_color="D9E1F2")
        fill_green = PatternFill(fill_type="solid", start_color="E2F0D9", end_color="E2F0D9")
        fill_red = PatternFill(fill_type="solid", start_color="FCE4D6", end_color="FCE4D6")

        thin_border = Border(
            left=Side(style="thin", color="BFBFBF"),
            right=Side(style="thin", color="BFBFBF"),
            top=Side(style="thin", color="BFBFBF"),
            bottom=Side(style="thin", color="BFBFBF")
        )

        # 4. Título Principal
        ws.merge_cells("B2:R2")
        title_cell = ws["B2"]
        title_cell.value = _sanitize_excel_text(f"REPORTE OFICIAL DE CONCILIACIÓN — {comp.name}")
        title_cell.font = font_title
        title_cell.alignment = Alignment(horizontal="center")

        # 5. Bloque de Contraprestaciones (Filas 4 en adelante)
        ws["B4"] = "Tipo de Infraestructura"
        ws["C4"] = "Contraprestación Base"
        ws["E4"] = "Tarifa Diaria"
        ws["G4"] = "Tarifa Diaria al 55% (R55)"

        for col_name in ["B4", "C4", "E4", "G4"]:
            cell = ws[col_name]
            cell.font = font_header
            cell.fill = fill_header
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        ws.row_dimensions[4].height = 28

        infra_row_map = {}
        current_row = 5

        for infra, data in sorted(results.items()):
            ws.cell(row=current_row, column=2, value=_sanitize_excel_text(infra)).font = font_bold
            ws.cell(row=current_row, column=2).border = thin_border

            c_cell = ws.cell(row=current_row, column=3, value=data.get("contraprestacion", 0))
            c_cell.font = font_regular
            c_cell.number_format = "$#,##0.00"
            c_cell.border = thin_border

            # Fórmula Tarifa Diaria = C/30
            e_cell = ws.cell(row=current_row, column=5, value=f"=C{current_row}/30")
            e_cell.font = font_regular
            e_cell.number_format = "$#,##0.00"
            e_cell.border = thin_border

            # Fórmula R55 = E*0.55
            g_cell = ws.cell(row=current_row, column=7, value=f"=E{current_row}*0.55")
            g_cell.font = font_regular
            g_cell.number_format = "$#,##0.00"
            g_cell.border = thin_border

            infra_row_map[infra] = current_row
            current_row += 1

        # 6. Bloque de Novedades (Dejar 3 filas vacías)
        nov_start_row = current_row + 3

        prev_month_name = _format_spanish_month(getattr(comp, "month_previous", None), "Anterior")
        curr_month_name = _format_spanish_month(getattr(comp, "month_current", None), "Actual")

        # Encabezados Mes Anterior
        ws.cell(row=nov_start_row, column=2, value=f"Mes Anterior ({prev_month_name})").font = font_bold
        ws.merge_cells(start_row=nov_start_row, start_column=2, end_row=nov_start_row, end_column=9)
        ws.cell(row=nov_start_row, column=2).alignment = Alignment(horizontal="center")
        ws.cell(row=nov_start_row, column=2).fill = fill_sub_header

        # Encabezados Mes Actual
        ws.cell(row=nov_start_row, column=11, value=f"Mes Actual ({curr_month_name})").font = font_bold
        ws.merge_cells(start_row=nov_start_row, start_column=11, end_row=nov_start_row, end_column=18)
        ws.cell(row=nov_start_row, column=11).alignment = Alignment(horizontal="center")
        ws.cell(row=nov_start_row, column=11).fill = fill_sub_header

        ws.row_dimensions[nov_start_row].height = 22

        # Sub-encabezados de columnas
        sub_headers_marzo = [
            (2, "Infraestructura"), (3, "Cant. Act"), (4, "Cant. Canc"),
            (5, "Días Fact"), (7, "Fecha Novedad"), (9, "Resultado")
        ]
        sub_headers_abril = [
            (11, "Infraestructura"), (12, "Cant. Act"), (13, "Cant. Canc"),
            (14, "Días Fact"), (16, "Días sin Fact"), (18, "Resultado")
        ]

        sub_headers_row = nov_start_row + 1
        for col_idx, text_val in sub_headers_marzo:
            cell = ws.cell(row=sub_headers_row, column=col_idx, value=text_val)
            cell.font = font_header
            cell.fill = fill_header
            cell.alignment = Alignment(horizontal="center")
            cell.border = thin_border

        for col_idx, text_val in sub_headers_abril:
            cell = ws.cell(row=sub_headers_row, column=col_idx, value=text_val)
            cell.font = font_header
            cell.fill = fill_header
            cell.alignment = Alignment(horizontal="center")
            cell.border = thin_border

        ws.row_dimensions[sub_headers_row].height = 20

        # Llenar novedades fila a fila
        novedades_row = sub_headers_row + 1

        for infra, data in sorted(results.items()):
            infra_row_idx = infra_row_map[infra]

            # Listas de novedades
            marzo_items = []
            for act in data.get("marzo", {}).get("activaciones", []):
                marzo_items.append({"type": "ACT", "dia": act.get("dia", 0)})
            for canc in data.get("marzo", {}).get("cancelaciones", []):
                marzo_items.append({"type": "CANC", "dia": canc.get("dia", 0)})

            abril_items = []
            for act in data.get("abril", {}).get("activaciones", []):
                abril_items.append({"type": "ACT", "dias": act.get("dias", 0)})
            for canc in data.get("abril", {}).get("cancelaciones", []):
                abril_items.append({"type": "CANC", "dias_sin_facturar": canc.get("dias_sin_facturar", 0)})

            max_len = max(len(marzo_items), len(abril_items))
            for i in range(max_len):
                # Escribir Marzo si existe
                if i < len(marzo_items):
                    m_item = marzo_items[i]
                    ws.cell(row=novedades_row, column=2, value=_sanitize_excel_text(infra)).font = font_regular
                    ws.cell(row=novedades_row, column=2).border = thin_border

                    if m_item["type"] == "ACT":
                        ws.cell(row=novedades_row, column=3, value=1).font = font_regular # Cant Act
                        ws.cell(row=novedades_row, column=4, value=0).font = font_regular # Cant Canc
                        ws.cell(row=novedades_row, column=5, value=m_item["dia"]).font = font_regular # Días Fact
                        ws.cell(row=novedades_row, column=7, value=0).font = font_regular # Fecha Nov

                        # Resultado Act = R55 * Cant. Act * Días Fact
                        r_cell = ws.cell(row=novedades_row, column=9, value=f"=G{infra_row_idx}*C{novedades_row}*E{novedades_row}")
                    else:
                        ws.cell(row=novedades_row, column=3, value=0).font = font_regular
                        ws.cell(row=novedades_row, column=4, value=1).font = font_regular
                        ws.cell(row=novedades_row, column=5, value=0).font = font_regular
                        ws.cell(row=novedades_row, column=7, value=m_item["dia"]).font = font_regular

                        # Resultado Canc = R55 * Cant. Canc * Fecha Novedad (días)
                        r_cell = ws.cell(row=novedades_row, column=9, value=f"=G{infra_row_idx}*D{novedades_row}*G{novedades_row}")

                    r_cell.font = font_bold
                    r_cell.number_format = "$#,##0.00"
                    r_cell.border = thin_border
                else:
                    # Rellenar bordes vacíos
                    for c in [2, 3, 4, 5, 7, 9]:
                        ws.cell(row=novedades_row, column=c).border = thin_border

                # Escribir Abril si existe
                if i < len(abril_items):
                    a_item = abril_items[i]
                    ws.cell(row=novedades_row, column=11, value=_sanitize_excel_text(infra)).font = font_regular
                    ws.cell(row=novedades_row, column=11).border = thin_border

                    if a_item["type"] == "ACT":
                        ws.cell(row=novedades_row, column=12, value=1).font = font_regular
                        ws.cell(row=novedades_row, column=13, value=0).font = font_regular
                        ws.cell(row=novedades_row, column=14, value=a_item["dias"]).font = font_regular
                        ws.cell(row=novedades_row, column=16, value=0).font = font_regular

                        # Resultado Act = R55 * Cant. Act * Días Fact
                        r_cell = ws.cell(row=novedades_row, column=18, value=f"=G{infra_row_idx}*L{novedades_row}*N{novedades_row}")
                    else:
                        ws.cell(row=novedades_row, column=12, value=0).font = font_regular
                        ws.cell(row=novedades_row, column=13, value=1).font = font_regular
                        ws.cell(row=novedades_row, column=14, value=0).font = font_regular
                        ws.cell(row=novedades_row, column=16, value=a_item["dias_sin_facturar"]).font = font_regular

                        # Resultado Canc = R55 * Cant. Canc * Días sin Fact
                        r_cell = ws.cell(row=novedades_row, column=18, value=f"=G{infra_row_idx}*M{novedades_row}*P{novedades_row}")

                    r_cell.font = font_bold
                    r_cell.number_format = "$#,##0.00"
                    r_cell.border = thin_border
                else:
                    for c in [11, 12, 13, 14, 16, 18]:
                        ws.cell(row=novedades_row, column=c).border = thin_border

                novedades_row += 1

        # 7. Fila de Resultados Sumarizados
        total_row = novedades_row
        ws.cell(row=total_row, column=2, value="TOTAL GENERAL").font = font_bold
        ws.cell(row=total_row, column=2).border = thin_border

        # Sumas Marzo
        ws.cell(row=total_row, column=3, value=f"=SUM(C{sub_headers_row+1}:C{total_row-1})").font = font_bold
        ws.cell(row=total_row, column=3).border = thin_border
        ws.cell(row=total_row, column=4, value=f"=SUM(D{sub_headers_row+1}:D{total_row-1})").font = font_bold
        ws.cell(row=total_row, column=4).border = thin_border

        # Resultado Neto Marzo = Sum(Act) - Sum(Canc)
        r_mar_cell = ws.cell(row=total_row, column=9, value=f"=SUMIF(C{sub_headers_row+1}:C{total_row-1}, \">0\", I{sub_headers_row+1}:I{total_row-1}) - SUMIF(D{sub_headers_row+1}:D{total_row-1}, \">0\", I{sub_headers_row+1}:I{total_row-1})")
        r_mar_cell.font = font_bold
        r_mar_cell.number_format = "$#,##0.00"
        r_mar_cell.border = thin_border

        ws.cell(row=total_row, column=11, value="TOTAL GENERAL").font = font_bold
        ws.cell(row=total_row, column=11).border = thin_border

        # Sumas Abril
        ws.cell(row=total_row, column=12, value=f"=SUM(L{sub_headers_row+1}:L{total_row-1})").font = font_bold
        ws.cell(row=total_row, column=12).border = thin_border
        ws.cell(row=total_row, column=13, value=f"=SUM(M{sub_headers_row+1}:M{total_row-1})").font = font_bold
        ws.cell(row=total_row, column=13).border = thin_border

        # Resultado Neto Abril = Sum(Act) - Sum(Canc)
        r_abr_cell = ws.cell(row=total_row, column=18, value=f"=SUMIF(L{sub_headers_row+1}:L{total_row-1}, \">0\", R{sub_headers_row+1}:R{total_row-1}) - SUMIF(M{sub_headers_row+1}:M{total_row-1}, \">0\", R{sub_headers_row+1}:R{total_row-1})")
        r_abr_cell.font = font_bold
        r_abr_cell.number_format = "$#,##0.00"
        r_abr_cell.border = thin_border

        # Rellenar columnas vacías con bordes en fila total
        for c in [5, 7, 14, 16]:
            ws.cell(row=total_row, column=c).border = thin_border

        # 8. Bloque de Comparación y Cierre Final
        cierre_start = total_row + 4

        ws.cell(row=cierre_start, column=2, value="CIERRE DE CONCILIACIÓN").font = font_bold
        ws.merge_cells(start_row=cierre_start, start_column=2, end_row=cierre_start, end_column=9)
        ws.cell(row=cierre_start, column=2).alignment = Alignment(horizontal="center")
        ws.cell(row=cierre_start, column=2).fill = fill_sub_header

        # Fila Delta Real
        ws.cell(row=cierre_start+1, column=2, value="Diferencia Prefactura (Delta Real)").font = font_regular
        ws.cell(row=cierre_start+1, column=2).border = thin_border
        
        # Calcular delta real sumando las diferencias calculadas en results
        total_delta_real = sum(d.get("diferencia", 0) for d in results.values())
        diff_real_cell = ws.cell(row=cierre_start+1, column=3, value=total_delta_real)
        diff_real_cell.font = font_bold
        diff_real_cell.number_format = "$#,##0.00"
        diff_real_cell.border = thin_border

        # Fila Delta Calculado
        ws.cell(row=cierre_start+2, column=2, value="Resultado Final Motor (Delta Calculado)").font = font_regular
        ws.cell(row=cierre_start+2, column=2).border = thin_border
        
        # Resultado Final = I_neto + R_neto + AjusteAnual (si aplica)
        total_ajuste_anual = round(sum(d.get("ajuste_tarifario_anual", 0.0) for d in results.values()), 2)
        if total_ajuste_anual > 0:
            diff_calc_cell = ws.cell(row=cierre_start+2, column=3, value=f"=I{total_row}+R{total_row}+{total_ajuste_anual}")
        else:
            diff_calc_cell = ws.cell(row=cierre_start+2, column=3, value=f"=I{total_row}+R{total_row}")
        diff_calc_cell.font = font_bold
        diff_calc_cell.number_format = "$#,##0.00"
        diff_calc_cell.border = thin_border

        # Estado Conciliación
        ws.cell(row=cierre_start+3, column=2, value="Estado de la Conciliación").font = font_bold
        ws.cell(row=cierre_start+3, column=2).border = thin_border
        
        # Fórmula: IF(ABS(DeltaReal - DeltaCalculado) <= 1.00, "PASS", "FAIL")
        status_cell = ws.cell(row=cierre_start+3, column=3, value=f"=IF(ABS(C{cierre_start+1}-C{cierre_start+2})<=1.00, \"PASS\", \"FAIL\")")
        status_cell.font = font_bold
        status_cell.alignment = Alignment(horizontal="center")
        status_cell.border = thin_border

        # Bordes vacíos
        for r_offset in range(1, 4):
            for col_idx in range(4, 10):
                ws.cell(row=cierre_start+r_offset, column=col_idx).border = thin_border

        # 9. Auto-ajustar el ancho de las columnas
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or '')
                if val_str.startswith('='):
                    # No auto-ajustar por el tamaño de la fórmula string
                    continue
                max_len = max(max_len, len(val_str))
            ws.column_dimensions[col_letter].width = max(max_len + 3, 11)

        # Forzar anchos particulares para legibilidad
        ws.column_dimensions["B"].width = 30
        ws.column_dimensions["K"].width = 30

        # Guardar en memoria y retornar
        file_stream = io.BytesIO()
        wb.save(file_stream)
        file_stream.seek(0)

        filename = f"Resultado_Conciliacion_{comp.provider}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return file_stream, filename
