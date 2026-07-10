"""
test_enums.py — Tests unitarios de los enums del dominio.
Verifica valores, cobertura completa y compatibilidad str.
"""
import pytest

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.storage_type_enum import StorageTypeEnum


class TestProviderEnum:
    """Verifica que ProviderEnum tenga exactamente 4 valores."""

    def test_provider_values(self):
        assert ProviderEnum.CLARO_FIJO == "CLARO_FIJO"
        assert ProviderEnum.CW == "CW"
        assert ProviderEnum.MOVISTAR_FIJO == "MOVISTAR_FIJO"
        assert ProviderEnum.UFINET == "UFINET"

    def test_provider_count(self):
        assert len(ProviderEnum) == 4

    def test_provider_is_str(self):
        assert isinstance(ProviderEnum.CW, str)

    def test_provider_invalid_raises(self):
        with pytest.raises(ValueError):
            ProviderEnum("PROVEEDOR_INVALIDO")


class TestComparisonStatusEnum:
    """Verifica que ComparisonStatusEnum tenga exactamente 4 estados."""

    def test_status_values(self):
        assert ComparisonStatusEnum.BORRADOR == "BORRADOR"
        assert ComparisonStatusEnum.PROCESANDO == "PROCESANDO"
        assert ComparisonStatusEnum.COMPLETADA == "COMPLETADA"
        assert ComparisonStatusEnum.ERROR == "ERROR"

    def test_status_count(self):
        assert len(ComparisonStatusEnum) == 4

    def test_default_status(self):
        """El estado inicial siempre debe ser BORRADOR."""
        assert ComparisonStatusEnum.BORRADOR.value == "BORRADOR"


class TestStorageTypeEnum:
    """Verifica StorageTypeEnum con 3 valores."""

    def test_storage_values(self):
        assert StorageTypeEnum.LOCAL == "LOCAL"
        assert StorageTypeEnum.S3 == "S3"
        assert StorageTypeEnum.MINIO == "MINIO"

    def test_storage_count(self):
        assert len(StorageTypeEnum) == 3

    def test_default_is_local(self):
        assert StorageTypeEnum.LOCAL.value == "LOCAL"


class TestLogEventTypeEnum:
    """Verifica LogEventTypeEnum con 5 eventos."""

    def test_event_values(self):
        assert LogEventTypeEnum.COMPARISON_CREATED == "COMPARISON_CREATED"
        assert LogEventTypeEnum.FILE_UPLOADED == "FILE_UPLOADED"
        assert LogEventTypeEnum.COMPARISON_EXECUTED == "COMPARISON_EXECUTED"
        assert LogEventTypeEnum.EXPORT_GENERATED == "EXPORT_GENERATED"
        assert LogEventTypeEnum.ERROR == "ERROR"

    def test_event_count(self):
        assert len(LogEventTypeEnum) == 5


class TestLogSeverityEnum:
    """Verifica LogSeverityEnum con 3 niveles (Ajuste v2)."""

    def test_severity_values(self):
        assert LogSeverityEnum.INFO == "INFO"
        assert LogSeverityEnum.WARNING == "WARNING"
        assert LogSeverityEnum.ERROR == "ERROR"

    def test_severity_count(self):
        assert len(LogSeverityEnum) == 3

    def test_default_is_info(self):
        assert LogSeverityEnum.INFO.value == "INFO"
