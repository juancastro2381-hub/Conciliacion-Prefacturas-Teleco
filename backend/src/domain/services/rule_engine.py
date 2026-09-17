"""
Rule Engine Central de Conciliación Teleco.
Implementa una arquitectura extensible, determinística, inmutable y trazable
para evaluar las reglas de negocio comerciales de conciliación.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import datetime
from typing import Any
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.commercial_calendar import (
    to_commercial_day,
    calculate_activation_billed_days,
    calculate_cancellation_unbilled_days,
    is_last_calendar_day,
    COMMERCIAL_DAYS_PER_MONTH
)


@dataclass(frozen=True)
class RuleContext:
    """Contexto inmutable pasado a cada regla comercial para su evaluación."""
    record: dict[str, Any]
    provider: ProviderEnum
    month_current: datetime.date
    prefactura_prev_services: list[dict[str, Any]] = field(default_factory=list)
    prefactura_curr_services: list[dict[str, Any]] = field(default_factory=list)
    prefactura_prev_details: list[dict[str, Any]] = field(default_factory=list)
    prefactura_curr_details: list[dict[str, Any]] = field(default_factory=list)
    allowed_rate: float = 0.0
    extra_data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RuleExplanation:
    """
    Estructura inmutable estandarizada de explicación funcional del Motor de Conciliación (6 pasos).
    Obligatoria para todas las reglas comerciales (actuales y futuras).
    Orientada a analistas funcionales y de auditoría sin jerga técnica de código.
    """
    conclusion: str
    found: str
    evaluated: str
    evidence: str
    decided: str
    result: str

    def to_dict(self) -> dict[str, str]:
        return {
            "conclusion": self.conclusion,
            "found": self.found,
            "evaluated": self.evaluated,
            "evidence": self.evidence,
            "decided": self.decided,
            "result": self.result
        }

    def format_text(self) -> str:
        """Genera el texto plano explicativo formateado con los 6 pasos estandarizados."""
        return (
            f"1. Conclusión: {self.conclusion}\n"
            f"2. Qué encontró el motor: {self.found}\n"
            f"3. Qué condición evaluó: {self.evaluated}\n"
            f"4. Qué evidencia utilizó: {self.evidence}\n"
            f"5. Qué decisión tomó: {self.decided}\n"
            f"6. Resultado final: {self.result}"
        )


@dataclass(frozen=True)
class RuleResult:
    """Resultado inmutable devuelto por la evaluación de una regla."""
    rule_id: str
    rule_version: str
    name: str
    priority: int
    applied: bool
    target_attribute: str | None = None
    value_impact: float = 0.0
    days_impact: int = 0
    explanation: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ConflictRecord:
    """Registro de conflicto detectado y resuelto por prioridad entre reglas."""
    target_attribute: str
    applied_rule_id: str
    applied_rule_version: str
    applied_priority: int
    discarded_rules: list[dict[str, Any]]
    explanation: str


@dataclass
class CalculationTrace:
    """Trazabilidad estructurada paso a paso para auditoría y AI Audit Explanation Engine."""
    evaluated_rules: list[dict[str, Any]] = field(default_factory=list)
    applied_rules: list[dict[str, Any]] = field(default_factory=list)
    conflicts_resolved: list[dict[str, Any]] = field(default_factory=list)
    mathematical_breakdown: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "evaluated_rules": self.evaluated_rules,
            "applied_rules": self.applied_rules,
            "conflicts_resolved": self.conflicts_resolved,
            "mathematical_breakdown": self.mathematical_breakdown
        }


class BaseRule(ABC):
    """
    Clase base abstracta inmutable para toda regla comercial del sistema.
    Toda regla debe declarar prioridad única e implementar el estándar
    obligatorio de explicación funcional de 6 pasos (RuleExplanation).
    """
    rule_id: str
    rule_version: str
    name: str
    description: str
    priority: int  # Entero para ordenamiento determinístico (menor número = mayor prioridad)

    @abstractmethod
    def applies(self, context: RuleContext) -> bool:
        """Determina si la regla aplica sobre el contexto dado sin mutar el estado."""
        pass

    @abstractmethod
    def evaluate(self, context: RuleContext) -> RuleResult:
        """Evalúa la regla de forma pura y retorna un RuleResult inmutable."""
        pass


class CommercialCalendar30DaysRule(BaseRule):
    """
    R-001: Regla de Calendario Comercial 30 Días.
    Mapea cualquier mes (28, 29, 30, 31 días) a 30 días comerciales mediante el Servicio Central.
    Se considera APLICADA funcionalmente cuando se aplican reglas comerciales especiales (Feb 28/29, día 31, etc.).
    `Procesados` = Total novedades evaluadas por Servicio Central.
    `Normalizados` = Cantidad de novedades donde aplicó regla comercial especial.
    """
    rule_id = "R-001"
    rule_version = "1.0.0"
    name = "Calendario Comercial 30 Días"
    description = "Mapea todos los meses a 30 días comerciales y normaliza activaciones y cancelaciones."
    priority = 10

    def applies(self, context: RuleContext) -> bool:
        evidence = context.extra_data.get("commercial_calendar_evidence") if context.extra_data else None
        normalizaciones = getattr(evidence, "normalizaciones", []) if evidence else []
        normalizaciones_especiales = [
            r for r in normalizaciones if getattr(r, "es_normalizacion_comercial", False)
        ]
        return len(normalizaciones_especiales) > 0

    def evaluate(self, context: RuleContext) -> RuleResult:
        evidence = context.extra_data.get("commercial_calendar_evidence") if context.extra_data else None
        normalizaciones = getattr(evidence, "normalizaciones", []) if evidence else []
        normalizaciones_especiales = [
            r for r in normalizaciones if getattr(r, "es_normalizacion_comercial", False)
        ]

        total_procesados = len(normalizaciones)
        total_normalizados = len(normalizaciones_especiales)
        tenedor_map = context.extra_data.get("tenedor_by_marquilla", {}) if context.extra_data else {}

        if self.applies(context) and total_normalizados > 0:
            explanation_obj = RuleExplanation(
                conclusion="Regla aplicada correctamente.",
                found=f"El Servicio Central evaluó {total_procesados} novedad(es) correspondiente(s) al período analizado.",
                evaluated="Evaluó si las novedades registraron fechas de inicio o cancelación en cierres de febrero (días 28/29) o días 31 para su normalización al calendario comercial de 30 días.",
                evidence=f"De las {total_procesados} novedad(es) evaluadas por el Servicio Central, {total_normalizados} cumplieron las condiciones de normalización de la Regla R-001 (Calendario Comercial).",
                decided=f"Normalizó {total_normalizados} novedad(es) del día original registrado al Día Comercial 30. Las demás novedades fueron evaluadas por el Servicio Central, pero no requirieron normalización bajo esta regla.",
                result=f"{total_normalizados} novedad(es) ajustada(s) mediante la Regla Calendario Comercial sin generar impacto económico ($0,00 COP). El detalle individual de cada caso puede consultarse en la tabla de auditoría."
            )
            records_list = [
                {
                    "marquilla": r.marquilla,
                    "nombre_tenedor": tenedor_map.get(r.marquilla, "No encontrado"),
                    "tipo_novedad": r.tipo_novedad,
                    "fecha_original": str(r.fecha_original) if r.fecha_original else "N/A",
                    "dia_original": r.dia_original if r.dia_original is not None else "N/A",
                    "dia_comercial": r.dia_comercial_resultante,
                    "resultado": "Normalizada" if getattr(r, "es_normalizacion_comercial", False) else "Sin cambio",
                    "motivo": r.motivo_normalizacion
                } for r in normalizaciones
            ]
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                target_attribute="dias_comerciales_normalizados",
                days_impact=0,
                value_impact=0.0,
                explanation=explanation_obj.format_text(),
                metadata={
                    "total_procesados": total_procesados,
                    "total_normalizados": total_normalizados,
                    "total_normalizaciones": total_normalizados,
                    "structured_explanation": explanation_obj.to_dict(),
                    "records": records_list
                }
            )

        explanation_obj = RuleExplanation(
            conclusion="Regla evaluada pero no fue necesaria su aplicación.",
            found=f"El Servicio Central evaluó {total_procesados} novedad(es) correspondiente(s) al período analizado.",
            evaluated="Evaluó si las novedades registraron fechas de inicio o cancelación en cierres de febrero (días 28/29) o días 31 para normalización a 30 días comerciales.",
            evidence=f"Análisis de {total_procesados} novedad(es) evaluadas, de las cuales ninguna presentó fechas de cierre comercial especial (febrero 28/29 o días 31).",
            decided="Determinó mantener los días comerciales estándar de facturación sin aplicar ajustes de normalización especial.",
            result="0 novedades normalizadas por la Regla Calendario Comercial sin generar impacto económico ($0,00 COP). El detalle individual de cada caso puede consultarse en la tabla de auditoría."
        )
        records_list = [
            {
                "marquilla": r.marquilla,
                "nombre_tenedor": tenedor_map.get(r.marquilla, "No encontrado"),
                "tipo_novedad": r.tipo_novedad,
                "fecha_original": str(r.fecha_original) if r.fecha_original else "N/A",
                "dia_original": r.dia_original if r.dia_original is not None else "N/A",
                "dia_comercial": r.dia_comercial_resultante,
                "resultado": "No aplicó",
                "motivo": r.motivo_normalizacion
            } for r in normalizaciones
        ]
        return RuleResult(
            rule_id=self.rule_id,
            rule_version=self.rule_version,
            name=self.name,
            priority=self.priority,
            applied=False,
            target_attribute="dias_comerciales_normalizados",
            value_impact=0.0,
            explanation=explanation_obj.format_text(),
            metadata={
                "total_procesados": total_procesados,
                "total_normalizados": 0,
                "total_normalizaciones": 0,
                "structured_explanation": explanation_obj.to_dict(),
                "records": records_list
            }
        )


class AnnualTariffIPCAdjustmentRule(BaseRule):
    """
    R-002: Regla de Ajuste Tarifario Anual IPC (Diciembre -> Enero).
    Aplica únicamente cuando el mes actual de comparación es Enero (month_current.month == 1).
    Aplica la tasa configurada (ej. 5.1%) sobre la tarifa base de contraprestación de diciembre.
    """
    rule_id = "R-002"
    rule_version = "1.0.0"
    name = "Ajuste Tarifario Anual IPC (Enero)"
    description = "Aplica incremento porcentual anual de vigencia para comparaciones del mes de Enero."
    priority = 20

    def applies(self, context: RuleContext) -> bool:
        base_dec_55 = context.extra_data.get("base_dec_55", 0.0) if context.extra_data else 0.0
        return context.month_current.month == 1 and context.allowed_rate > 0.0 and base_dec_55 > 0.0

    def evaluate(self, context: RuleContext) -> RuleResult:
        rate = context.allowed_rate
        pct = rate * 100.0
        base_dec_55 = context.extra_data.get("base_dec_55", 0.0) if context.extra_data else 0.0
        monetary_impact = round(base_dec_55 * rate, 2) if base_dec_55 > 0 else 0.0

        if self.applies(context):
            explanation_obj = RuleExplanation(
                conclusion="Regla aplicada correctamente.",
                found=f"El motor identificó un cambio de vigencia tarifaria en la comparación del período Enero {context.month_current.year} con facturación continua de Diciembre.",
                evaluated="Evaluó si el período evaluado correspondía al mes de Enero y si la tasa de reajuste tarifario anual por IPC configurada era mayor al 0,00%.",
                evidence=f"Facturación continua de Diciembre por ${base_dec_55:,.2f} COP y tasa IPC configurada del {pct:.2f}%.",
                decided=f"Aplicó el incremento porcentual anual del {pct:.2f}% sobre la tarifa base de contraprestación de Diciembre.",
                result=f"Ajuste tarifario anual IPC calculado con un impacto económico de +${monetary_impact:,.2f} COP sobre el cálculo del motor."
            )
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                target_attribute="ajuste_tarifario_anual",
                value_impact=monetary_impact,
                explanation=explanation_obj.format_text(),
                metadata={
                    "allowed_rate": rate,
                    "percent": pct,
                    "monetary_impact": monetary_impact,
                    "base_dec_55": base_dec_55,
                    "structured_explanation": explanation_obj.to_dict()
                }
            )
        else:
            if context.month_current.month != 1:
                conclusion = "Regla no corresponde para este período."
                decided_text = "Determinó no aplicar ajuste IPC debido a que el período evaluado no corresponde a un cruce de vigencia anual (mes de Enero)."
                evidencia_text = f"Período evaluado: {context.month_current.month}/{context.month_current.year} (no es mes de Enero)."
            elif context.allowed_rate <= 0.0:
                conclusion = "Regla evaluada pero no fue necesaria su aplicación."
                decided_text = "Determinó no aplicar ajuste IPC al no existir una tasa de incremento porcentual configurada superior al 0,00%."
                evidencia_text = f"Tasa IPC configurada: {pct:.2f}%."
            else:
                conclusion = "Regla evaluada pero no fue necesaria su aplicación."
                decided_text = "Determinó no aplicar ajuste IPC debido a que no existe facturación continua en Diciembre ($0,00 COP)."
                evidencia_text = f"Facturación continua de Diciembre: ${base_dec_55:,.2f} COP."

            explanation_obj = RuleExplanation(
                conclusion=conclusion,
                found=f"El motor analizó los parámetros de vigencia tarifaria para el período {context.month_current.month}/{context.month_current.year}.",
                evaluated="Evaluó la vigencia contractual en Enero, la disponibilidad de la tasa de incremento IPC y la existencia de facturación continua en Diciembre.",
                evidence=evidencia_text,
                decided=decided_text,
                result="0 ajustes aplicados por IPC sin generar impacto económico ($0,00 COP)."
            )
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=False,
                target_attribute="ajuste_tarifario_anual",
                value_impact=0.0,
                explanation=explanation_obj.format_text(),
                metadata={
                    "allowed_rate": rate,
                    "percent": pct,
                    "base_dec_55": base_dec_55,
                    "structured_explanation": explanation_obj.to_dict()
                }
            )


class DualMovementIndependenceRule(BaseRule):
    """
    R-003: Regla de Independencia de Movimientos Duales.
    Si una marquilla registra tanto Activación como Cancelación dentro del mismo mes,
    registra ambos movimientos independientemente en el análisis de auditoría.
    """
    rule_id = "R-003"
    rule_version = "1.0.0"
    name = "Independencia de Movimientos Duales"
    description = "Calcula activaciones y cancelaciones como dos movimientos independientes si ocurren en el mismo mes."
    priority = 30

    def applies(self, context: RuleContext) -> bool:
        rec = context.record
        novedades = rec.get("novedades", [])
        return "ACTIVACION" in novedades and "CANCELACION" in novedades

    def evaluate(self, context: RuleContext) -> RuleResult:
        rec = context.record
        novedades = rec.get("novedades", [])
        is_dual = "ACTIVACION" in novedades and "CANCELACION" in novedades

        if is_dual:
            explanation_obj = RuleExplanation(
                conclusion="Regla aplicada correctamente.",
                found="El motor detectó la coexistencia simultánea de registros de Activación y Cancelación para el mismo servicio en el mismo período mensual.",
                evaluated="Evaluó si los movimientos debían liquidarse de forma independiente sin netearse ni anular su trazabilidad funcional.",
                evidence="Registro simultáneo de novedades de Activación y Cancelación en el período evaluado.",
                decided="Calculó e independizó de forma autónoma el valor cobrado por días activos de activación y el descuento por días no facturados de cancelación.",
                result="2 movimientos evaluados e independizados en el análisis de auditoría sin alteración de días ni impacto de la regla ($0,00 COP)."
            )
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                target_attribute="movimiento_dual",
                explanation=explanation_obj.format_text(),
                metadata={
                    "dual_movement": True,
                    "structured_explanation": explanation_obj.to_dict()
                }
            )
        else:
            explanation_obj = RuleExplanation(
                conclusion="Regla evaluada pero no fue necesaria su aplicación.",
                found="El motor analizó la composición de novedades registradas para el servicio en el período evaluado.",
                evaluated="Evaluó la existencia simultánea de movimientos de Activación y Cancelación en la misma línea durante el mes.",
                evidence=f"Novedades registradas en el servicio: {', '.join(novedades) if novedades else 'Ninguna'}.",
                decided="Constató que el servicio no registra movimientos duales en el mes, procesando la novedad mediante el flujo estándar.",
                result="0 movimientos duales requeridos sin generar impacto económico ($0,00 COP)."
            )
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=False,
                target_attribute="movimiento_dual",
                explanation=explanation_obj.format_text(),
                metadata={
                    "dual_movement": False,
                    "structured_explanation": explanation_obj.to_dict()
                }
            )


class DecimalRoundingToleranceRule(BaseRule):
    """
    R-004: Regla Oficial de Tolerancia Monetaria por Redondeo de Decimales ($1,00 COP Fijo).
    Evalúa si la diferencia absoluta entre el Delta Real Prefactura y el Delta Calculado Motor
    se encuentra dentro del umbral estricto y rígido de tolerancia de hasta $1.00 COP máximo.
    """
    rule_id = "R-004"
    rule_version = "1.2.0"
    name = "Tolerancia Monetaria por Redondeo de Decimales ($1,00 COP Fijo)"
    description = "Absorbe diferencias decimales menores o iguales al umbral máximo rígido de $1.00 COP clasificando la conciliación como PASS por Redondeo."
    priority = 40

    def applies(self, context: RuleContext) -> bool:
        tolerance = 1.00
        abs_diff = context.extra_data.get("diferencia_absoluta", 0.0) if context.extra_data else 0.0
        return 0.0 < abs_diff <= tolerance

    def evaluate(self, context: RuleContext) -> RuleResult:
        tolerance = 1.00
        base_tolerance = 1.00
        contributing_lines = context.extra_data.get("contributing_lines", 0) if context.extra_data else 0
        abs_diff = context.extra_data.get("diferencia_absoluta", 0.0) if context.extra_data else 0.0

        if self.applies(context):
            explanation_obj = RuleExplanation(
                conclusion="Regla aplicada correctamente.",
                found=f"El motor detectó una diferencia monetaria residual de ${abs_diff:,.2f} COP entre la variación real de la prefactura y el valor calculado por el motor.",
                evaluated="Evaluó si la diferencia monetaria absoluta era menor o igual al umbral oficial de tolerancia por redondeo de centavos (<= $1,00 COP).",
                evidence=f"Diferencia absoluta de ${abs_diff:,.2f} COP frente al umbral estricto de tolerancia de ${tolerance:,.2f} COP ({contributing_lines:,} líneas monetarias).",
                decided=f"Absorbió la diferencia monetaria decimal de ${abs_diff:,.2f} COP al ubicarse dentro del umbral oficial de $1,00 COP máximo.",
                result=f"1 servicio clasificado exitosamente como PASS por Redondeo absorbiendo una diferencia de ${abs_diff:,.2f} COP."
            )
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                target_attribute="status_tolerancia_redondeo",
                value_impact=abs_diff,
                explanation=explanation_obj.format_text(),
                metadata={
                    "diferencia_absoluta": abs_diff,
                    "tolerance": tolerance,
                    "base_tolerance": base_tolerance,
                    "contributing_lines": contributing_lines,
                    "absorbed_by_rounding": True,
                    "structured_explanation": explanation_obj.to_dict()
                }
            )
        else:
            explanation_obj = RuleExplanation(
                conclusion="Regla evaluada pero no fue necesaria su aplicación.",
                found=f"El motor analizó la diferencia entre la variación real de la prefactura y el valor calculado por el motor (${abs_diff:,.2f} COP).",
                evaluated=f"Evaluó si la diferencia absoluta se encontraba dentro del rango de tolerancia por redondeo (0.00 < diferencia <= ${tolerance:,.2f} COP).",
                evidence=f"Diferencia de ${abs_diff:,.2f} COP frente al umbral de tolerancia justificado de ${tolerance:,.2f} COP ({contributing_lines:,} líneas monetarias contribuyentes).",
                decided="Determinó no aplicar absorción por redondeo al ser la coincidencia exacta ($0,00 COP) o superar el umbral máximo de tolerancia justificado.",
                result="0 ajustes por redondeo aplicados sin generar impacto económico ($0,00 COP)."
            )
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=False,
                target_attribute="status_tolerancia_redondeo",
                value_impact=0.0,
                explanation=explanation_obj.format_text(),
                metadata={
                    "diferencia_absoluta": abs_diff,
                    "tolerance": tolerance,
                    "base_tolerance": base_tolerance,
                    "contributing_lines": contributing_lines,
                    "absorbed_by_rounding": False,
                    "structured_explanation": explanation_obj.to_dict()
                }
            )



class RuleEngine:
    """
    Motor Central de Reglas Determinístico, Extensible e Inmutable.
    Gestiona el registro, la ordenación determinística por prioridad,
    la detección de conflictos y la trazabilidad de evaluaciones.
    """
    def __init__(self):
        self._rules: list[BaseRule] = []
        # Registrar reglas por defecto
        self.register_rule(CommercialCalendar30DaysRule())
        self.register_rule(AnnualTariffIPCAdjustmentRule())
        self.register_rule(DualMovementIndependenceRule())
        self.register_rule(DecimalRoundingToleranceRule())

    def register_rule(self, rule: BaseRule) -> None:
        """Registra una nueva regla y ordena la lista de reglas en forma determinística por prioridad."""
        # Evitar duplicados por rule_id
        self._rules = [r for r in self._rules if r.rule_id != rule.rule_id]
        self._rules.append(rule)
        # Ordenar estrictamente por prioridad entera (menor número = mayor prioridad)
        self._rules.sort(key=lambda r: r.priority)

    def evaluate(self, context: RuleContext) -> tuple[list[RuleResult], CalculationTrace]:
        """
        Evalúa todas las reglas registradas sobre el contexto dado.
        Retorna la lista de RuleResults inmutables y la trazabilidad completa (CalculationTrace).
        Detecta y resuelve cualquier conflicto de atributo según la prioridad declarada.
        """
        results: list[RuleResult] = []
        trace = CalculationTrace()

        # Rastrear qué reglas aplicaron sobre cada target_attribute
        attribute_applied_rules: dict[str, list[RuleResult]] = {}

        for rule in self._rules:
            res = rule.evaluate(context)
            
            trace.evaluated_rules.append({
                "rule_id": res.rule_id,
                "rule_version": res.rule_version,
                "name": res.name,
                "priority": res.priority,
                "applies": res.applied,
                "target_attribute": res.target_attribute,
                "value_impact": res.value_impact,
                "days_impact": res.days_impact,
                "explanation": res.explanation,
                "metadata": res.metadata
            })

            if res.applied:
                results.append(res)
                trace.applied_rules.append({
                    "rule_id": res.rule_id,
                    "rule_version": res.rule_version,
                    "name": res.name,
                    "priority": res.priority,
                    "target_attribute": res.target_attribute,
                    "value_impact": res.value_impact,
                    "days_impact": res.days_impact,
                    "explanation": res.explanation
                })

                if res.target_attribute:
                    if res.target_attribute not in attribute_applied_rules:
                        attribute_applied_rules[res.target_attribute] = []
                    attribute_applied_rules[res.target_attribute].append(res)

        # Detección y Resolución de Conflictos entre Reglas que afectan el mismo atributo
        for attr, rule_results in attribute_applied_rules.items():
            if len(rule_results) > 1:
                # Múltiples reglas afectaron el mismo atributo -> Resolver por mayor prioridad (menor número)
                sorted_by_priority = sorted(rule_results, key=lambda r: r.priority)
                winning_rule = sorted_by_priority[0]
                discarded = sorted_by_priority[1:]

                discarded_info = [
                    {
                        "rule_id": r.rule_id,
                        "rule_version": r.rule_version,
                        "priority": r.priority,
                        "explanation": r.explanation
                    }
                    for r in discarded
                ]

                conflict_rec = {
                    "target_attribute": attr,
                    "applied_rule_id": winning_rule.rule_id,
                    "applied_rule_version": winning_rule.rule_version,
                    "applied_priority": winning_rule.priority,
                    "discarded_rules": discarded_info,
                    "explanation": f"Conflicto en atributo '{attr}' resuelto a favor de {winning_rule.rule_id} por tener prioridad {winning_rule.priority} sobre las reglas descartadas."
                }
                trace.conflicts_resolved.append(conflict_rec)

        return results, trace


# Instancia singleton del motor de reglas
default_rule_engine = RuleEngine()
