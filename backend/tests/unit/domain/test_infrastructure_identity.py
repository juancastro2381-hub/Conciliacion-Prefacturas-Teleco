"""
Unit tests for Canonical Infrastructure Identity Resolution (infrastructure_identity.py / KB-R-009).
"""
import pytest

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.infrastructure_identity import (
    CanonicalResolution,
    InfrastructureIdentityResolver,
    canonicalize_infrastructure_key,
    extract_rack_capacity,
)


def test_extract_rack_capacity_leading_zeros_and_isolation():
    assert extract_rack_capacity("07 UNIDADES DE RACK") == 7
    assert extract_rack_capacity("7 UNIDADES DE RACK") == 7
    assert extract_rack_capacity("7UR_UFINET") == 7
    assert extract_rack_capacity("07UR_UFINET") == 7
    assert extract_rack_capacity("7UR_LAZUS") == 7
    assert extract_rack_capacity("LAZUS_7UR") == 7
    assert extract_rack_capacity("C&W_RACK_7UR") == 7
    assert extract_rack_capacity("MOVISTAR_7UR") == 7
    assert extract_rack_capacity("MOVISTAR_21UR") == 21
    assert extract_rack_capacity("21 UNIDADES DE RACK") == 21
    assert extract_rack_capacity("42UR_UFINET") == 42
    assert extract_rack_capacity("42 UNIDADES DE RACK_CL") == 42
    assert extract_rack_capacity("MOVISTAR_42UR") == 42
    # Generic RACK without numeric capacity must NOT fabricate a capacity
    assert extract_rack_capacity("SERVICIO DE RACK") is None
    assert extract_rack_capacity("SERVICIO DE DATOS") is None


def test_ufinet_07ur_canonical_resolution():
    resolver = InfrastructureIdentityResolver(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=[{"infraestructura": "42 UNIDADES DE RACK", "contraprestacion": 7375449.86, "total_55": 4056497.43}],
        prefactura_curr_services=[
            {"infraestructura": "42 UNIDADES DE RACK", "contraprestacion": 7375449.86, "total_55": 4056497.43},
            {"infraestructura": "07 UNIDADES DE RACK", "contraprestacion": 1475089.0, "total_55": 432692.63},
        ],
    )

    r_sum = resolver.resolve("07 UNIDADES DE RACK")
    r_bkp = resolver.resolve("7UR_UFINET")
    r_42 = resolver.resolve("42UR_UFINET")

    assert r_sum.canonical_key == "7 UNIDADES DE RACK"
    assert r_bkp.canonical_key == "7 UNIDADES DE RACK"
    assert r_sum.display_key == "07 UNIDADES DE RACK"
    assert r_bkp.display_key == "07 UNIDADES DE RACK"
    assert r_bkp.raw_description == "7UR_UFINET"
    assert r_bkp.is_mapped_to_summary is True
    assert r_bkp.mapping_method == "CANONICAL_RACK_CAPACITY"

    assert r_42.canonical_key == "42 UNIDADES DE RACK"
    assert r_42.display_key == "42 UNIDADES DE RACK"
    assert r_42.display_key != r_bkp.display_key


def test_rack_capacities_7_21_42_strictly_distinct_across_providers():
    for provider in (ProviderEnum.CW, ProviderEnum.MOVISTAR_FIJO, ProviderEnum.UFINET, ProviderEnum.CLARO_FIJO):
        k7, _, c7 = canonicalize_infrastructure_key(provider, "RACK_07UR")
        k21, _, c21 = canonicalize_infrastructure_key(provider, "RACK_21UR")
        k42, _, c42 = canonicalize_infrastructure_key(provider, "RACK_42UR")
        assert len({k7, k21, k42}) == 3
        assert (c7, c21, c42) == (7, 21, 42)


def test_provider_family_resolution_and_unmapped_isolation():
    # CW keeps short family names; MIXTO takes precedence over DATOS/VOZ
    assert canonicalize_infrastructure_key(ProviderEnum.CW, "LAZUS_MIXTO")[0] == "MIXTO"
    assert canonicalize_infrastructure_key(ProviderEnum.CW, "LAZUS_DATOS")[0] == "DATOS"
    assert canonicalize_infrastructure_key(ProviderEnum.CLARO_FIJO, "TELEVISION FIBRA OPTICA_CL")[0] == "FIBRA OPTICA TV"
    assert canonicalize_infrastructure_key(ProviderEnum.CLARO_FIJO, "CLARO FIJO_TV METROS") == ("CLARO FIJO_TV METROS", "FALLBACK_UNMAPPED", None)

    resolver = InfrastructureIdentityResolver(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=[{"infraestructura": "FIBRA OPTICA", "contraprestacion": 1000.0, "total_55": 550.0}],
        prefactura_curr_services=[{"infraestructura": "FIBRA OPTICA", "contraprestacion": 1000.0, "total_55": 550.0}],
    )
    unmapped = resolver.resolve("CLARO FIJO_TV METROS")
    assert isinstance(unmapped, CanonicalResolution)
    assert unmapped.is_mapped_to_summary is False
    assert unmapped.mapping_method == "FALLBACK_UNMAPPED"

    # Frozen immutability
    with pytest.raises(AttributeError):
        unmapped.display_key = "MUTATED"  # type: ignore[misc]


def test_w01_generic_unidades_not_rack_capacity_and_phantom_predicate_parity():
    """W-01 & W-04: Generic 'UNIDADES' without 'DE RACK' must NOT match rack capacity; authoritative phantom predicate."""
    # Valid explicit rack formats
    assert extract_rack_capacity("07 UNIDADES DE RACK") == 7
    assert extract_rack_capacity("1 UNIDAD DE RACK") == 1
    assert extract_rack_capacity("7UR_UFINET") == 7
    assert extract_rack_capacity("42UR") == 42
    assert extract_rack_capacity("21 UNIDADES DE RACK") == 21

    # Generic units without 'DE RACK' or 'UR' must NOT guess rack capacity
    assert extract_rack_capacity("10 UNIDADES ENLACE") is None
    assert extract_rack_capacity("10 UNIDADES") is None
    assert extract_rack_capacity("5 UNIDADES DE FIBRA") is None

    for prov in (ProviderEnum.UFINET, ProviderEnum.CW, ProviderEnum.MOVISTAR_FIJO, ProviderEnum.CLARO_FIJO):
        key, method, cap = canonicalize_infrastructure_key(prov, "10 UNIDADES ENLACE")
        assert key == "10 UNIDADES ENLACE"
        assert method == "FALLBACK_UNMAPPED"
        assert cap is None

    # Authoritative phantom zero-tariff predicate checks summary membership and positive tariff
    resolver = InfrastructureIdentityResolver(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=[{"infraestructura": "FIBRA OPTICA", "contraprestacion": 1000.0, "total_55": 550.0}],
        prefactura_curr_services=[{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 0.0, "total_55": 0.0}],
        defined_services=["SERVICIO DE DATOS", "SERVICIO DE VIDEO", "FIBRA OPTICA"],
    )
    # Mapped to summary -> NOT phantom even if contraprestacion == 0
    assert resolver.is_phantom_zero_tariff(resolver.resolve("CLARO FIJO_DATOS")) is False
    assert resolver.is_phantom_zero_tariff(resolver.resolve("CLARO FIJO_FIBRA OPTICA")) is False
    # In defined_services ONLY (absent from summaries, $0 tariff) -> IS phantom
    assert resolver.is_phantom_zero_tariff(resolver.resolve("CLARO FIJO_VIDEO")) is True
    # Completely unknown -> IS phantom
    assert resolver.is_phantom_zero_tariff(resolver.resolve("CLARO FIJO_TV METROS")) is True

