"""
Resolución Canónica de Identidad de Infraestructura y Unidades Comerciales (KB-R-009).

Desacopla las claves internas de conciliación de las variantes textuales entre:
- Prefactura Anterior (Resumen / Detalle)
- Prefactura Actual (Resumen / Detalle)
- BackUp JD Actual

Garantías:
1. Preserva el texto fuente original para trazabilidad forense.
2. Mantiene aislamiento estricto por capacidad de rack (7, 21, 42 UR nunca se mezclan).
3. Ancla las claves de salida al nombre exacto del resumen de prefactura (display_key).
4. Nunca utiliza igualdad monetaria (total_55) como criterio único de identidad.
"""
from dataclasses import dataclass
import re
from types import MappingProxyType

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import normalize_name

_RACK_CAPACITY_RE = re.compile(
    r"(?:^|[^A-Z0-9])0*(\d+)\s*(?:UR|UNIDAD(?:ES)?\s+DE\s+RACK)(?:$|[^A-Z0-9])"
)
_RACK_PREFIX_CAPACITY_RE = re.compile(
    r"(?:^|[^A-Z0-9])RACK[\s_-]+0*(\d+)(?:$|[^A-Z0-9])"
)


@dataclass(frozen=True)
class CanonicalResolution:
    """Resultado determinístico e inmutable de resolución de identidad de infraestructura."""
    raw_description: str
    canonical_key: str
    display_key: str
    mapping_method: str
    is_mapped_to_summary: bool
    capacity_units: int | None = None
    rule_id: str = "KB-R-009"
    rule_version: str = "1.0.0"

    def to_dict(self) -> dict:
        return {
            "raw_description": self.raw_description,
            "canonical_key": self.canonical_key,
            "display_key": self.display_key,
            "mapping_method": self.mapping_method,
            "is_mapped_to_summary": self.is_mapped_to_summary,
            "capacity_units": self.capacity_units,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
        }


def extract_rack_capacity(normalized_text: str) -> int | None:
    """
    Extrae la capacidad numérica de unidades de rack eliminando ceros a la izquierda.
    Ej.: '07 UNIDADES DE RACK' -> 7, '7UR_UFINET' -> 7, '42UR_UFINET' -> 42.
    Nunca retorna capacidad si no existe un número explícito de UR/Unidades.
    """
    if not normalized_text:
        return None
    norm = normalize_name(normalized_text)
    match = _RACK_CAPACITY_RE.search(norm)
    if match:
        cap = int(match.group(1))
        return cap if cap > 0 else None
    prefix_match = _RACK_PREFIX_CAPACITY_RE.search(norm)
    if prefix_match:
        cap = int(prefix_match.group(1))
        return cap if cap > 0 else None
    return None


def canonicalize_infrastructure_key(
    provider: ProviderEnum,
    raw_desc: str,
) -> tuple[str, str, int | None]:
    """
    Calcula la tupla determinística (canonical_key, mapping_method, capacity_units)
    a partir del proveedor y la descripción bruta de servicio/infraestructura.
    """
    norm = normalize_name(raw_desc)
    if not norm:
        return ("", "EMPTY_DESCRIPTION", None)

    cap = extract_rack_capacity(norm)
    if cap is not None:
        return (f"{cap} UNIDADES DE RACK", "CANONICAL_RACK_CAPACITY", cap)

    if provider == ProviderEnum.CLARO_FIJO:
        if "FIBRA" in norm and ("TV" in norm or "TELEVISION" in norm):
            return ("FIBRA OPTICA TV", "CANONICAL_SERVICE_FAMILY", None)
        if "FIBRA" in norm:
            return ("FIBRA OPTICA", "CANONICAL_SERVICE_FAMILY", None)
        if "MIXTO" in norm:
            return ("SERVICIO MIXTO (VOZ - DATOS)", "CANONICAL_SERVICE_FAMILY", None)
        if "PUERTO" in norm:
            return ("SERVICIO DE PUERTO OPTICO", "CANONICAL_SERVICE_FAMILY", None)
        if "DATOS" in norm:
            return ("SERVICIO DE DATOS", "CANONICAL_SERVICE_FAMILY", None)
        if "VOZ" in norm:
            return ("SERVICIO DE VOZ", "CANONICAL_SERVICE_FAMILY", None)
        if "VIDEO" in norm:
            return ("SERVICIO DE VIDEO", "CANONICAL_SERVICE_FAMILY", None)
        if "INTERWAN" in norm:
            return ("SERVICIO DE INTERWAN", "CANONICAL_SERVICE_FAMILY", None)

    elif provider == ProviderEnum.CW:
        if "MIXTO" in norm:
            return ("MIXTO", "CANONICAL_SERVICE_FAMILY", None)
        if "DATOS" in norm:
            return ("DATOS", "CANONICAL_SERVICE_FAMILY", None)
        if "INTERWAN" in norm:
            return ("INTERWAN", "CANONICAL_SERVICE_FAMILY", None)
        if "VIDEO" in norm:
            return ("VIDEO", "CANONICAL_SERVICE_FAMILY", None)
        if "VOZ" in norm:
            return ("VOZ", "CANONICAL_SERVICE_FAMILY", None)
        if "PUERTO" in norm:
            return ("SERVICIO DE PUERTO OPTICO", "CANONICAL_SERVICE_FAMILY", None)
        if "FIBRA" in norm:
            return ("FIBRA OPTICA", "CANONICAL_SERVICE_FAMILY", None)

    elif provider == ProviderEnum.MOVISTAR_FIJO:
        if "MIXTO" in norm:
            return ("SERVICIO MIXTO (VOZ - DATOS)", "CANONICAL_SERVICE_FAMILY", None)
        if "DATOS" in norm:
            return ("SERVICIO DE DATOS", "CANONICAL_SERVICE_FAMILY", None)
        if "INTERWAN" in norm:
            return ("SERVICIO DE INTERWAN", "CANONICAL_SERVICE_FAMILY", None)
        if "VIDEO" in norm:
            return ("SERVICIO DE VIDEO", "CANONICAL_SERVICE_FAMILY", None)
        if "VOZ" in norm:
            return ("SERVICIO DE VOZ", "CANONICAL_SERVICE_FAMILY", None)

    elif provider == ProviderEnum.UFINET:
        if "MIXTO" in norm:
            return ("SERVICIO MIXTO (VOZ - DATOS)", "CANONICAL_SERVICE_FAMILY", None)
        if "DATOS" in norm:
            return ("SERVICIO DE DATOS", "CANONICAL_SERVICE_FAMILY", None)
        if "INTERWAN" in norm:
            return ("SERVICIO DE INTERWAN", "CANONICAL_SERVICE_FAMILY", None)
        if "VIDEO" in norm:
            return ("SERVICIO DE VIDEO", "CANONICAL_SERVICE_FAMILY", None)
        if "VOZ" in norm:
            return ("SERVICIO DE VOZ", "CANONICAL_SERVICE_FAMILY", None)
        if "PUERTO" in norm:
            return ("SERVICIO DE PUERTO OPTICO", "CANONICAL_SERVICE_FAMILY", None)
        if "FIBRA" in norm:
            return ("FIBRA OPTICA", "CANONICAL_SERVICE_FAMILY", None)

    return (norm, "FALLBACK_UNMAPPED", None)


class InfrastructureIdentityResolver:
    """
    Resuelve cualquier descripción del resumen, detalle o BackUp JD hacia una única
    identidad canónica interna y ancla la clave de visualización al texto exacto del
    resumen de prefactura de la comparación.
    """

    def __init__(
        self,
        provider: ProviderEnum,
        prefactura_prev_services: list[dict] | None = None,
        prefactura_curr_services: list[dict] | None = None,
        defined_services: list[str] | None = None,
    ) -> None:
        self.provider = provider
        canonical_to_display: dict[str, str] = {}
        summary_canonical_keys: set[str] = set()
        summary_positive_tariff_keys: set[str] = set()

        # Priorizar nombres exactos de resumen de prefactura actual, luego anterior
        for service in prefactura_curr_services or []:
            raw_name = str(service.get("infraestructura") or "").strip()
            if not raw_name:
                continue
            display_name = normalize_name(raw_name)
            canonical_key, _, _ = canonicalize_infrastructure_key(provider, raw_name)
            summary_canonical_keys.add(canonical_key)
            if float(service.get("contraprestacion") or 0.0) > 0.0:
                summary_positive_tariff_keys.add(canonical_key)
            if canonical_key not in canonical_to_display:
                canonical_to_display[canonical_key] = display_name

        for service in prefactura_prev_services or []:
            raw_name = str(service.get("infraestructura") or "").strip()
            if not raw_name:
                continue
            display_name = normalize_name(raw_name)
            canonical_key, _, _ = canonicalize_infrastructure_key(provider, raw_name)
            summary_canonical_keys.add(canonical_key)
            if float(service.get("contraprestacion") or 0.0) > 0.0:
                summary_positive_tariff_keys.add(canonical_key)
            if canonical_key not in canonical_to_display:
                canonical_to_display[canonical_key] = display_name

        defined_canonical_keys: set[str] = set()
        for defined_name in defined_services or []:
            display_name = normalize_name(defined_name)
            canonical_key, _, _ = canonicalize_infrastructure_key(provider, defined_name)
            defined_canonical_keys.add(canonical_key)
            if canonical_key not in canonical_to_display:
                canonical_to_display[canonical_key] = display_name

        self._canonical_to_display: MappingProxyType[str, str] = MappingProxyType(canonical_to_display)
        self.summary_canonical_keys: frozenset[str] = frozenset(summary_canonical_keys)
        self.summary_positive_tariff_keys: frozenset[str] = frozenset(summary_positive_tariff_keys)
        self.defined_canonical_keys: frozenset[str] = frozenset(defined_canonical_keys)

    def is_phantom_zero_tariff(self, resolution: CanonicalResolution) -> bool:
        """
        Predicado único autoritativo (W-03 / W-04) para registros no mapeados a ningún resumen
        de prefactura y sin tarifa positiva en el período previo ni en el actual.
        """
        return (
            not resolution.is_mapped_to_summary
            and resolution.canonical_key not in self.summary_positive_tariff_keys
        )

    def resolve(self, raw_desc: str) -> CanonicalResolution:
        raw_str = str(raw_desc or "")
        canonical_key, method, cap = canonicalize_infrastructure_key(self.provider, raw_str)
        display_key = self._canonical_to_display.get(canonical_key, canonical_key)
        is_mapped_to_summary = canonical_key in self.summary_canonical_keys
        if method == "FALLBACK_UNMAPPED" and is_mapped_to_summary:
            method = "EXACT_SUMMARY_MATCH"
        elif method == "FALLBACK_UNMAPPED" and canonical_key in self.defined_canonical_keys:
            method = "DEFINED_CATALOG_MATCH"

        return CanonicalResolution(
            raw_description=raw_str,
            canonical_key=canonical_key,
            display_key=display_key,
            mapping_method=method,
            is_mapped_to_summary=is_mapped_to_summary,
            capacity_units=cap,
        )

    def get_summary_display_keys(self) -> list[str]:
        """Retorna todas las claves de visualización ancladas a resúmenes (curr/prev) y catálogo definido."""
        seen: set[str] = set()
        ordered: list[str] = []
        for canonical_key, display_key in self._canonical_to_display.items():
            if display_key not in seen:
                seen.add(display_key)
                ordered.append(display_key)
        return ordered
