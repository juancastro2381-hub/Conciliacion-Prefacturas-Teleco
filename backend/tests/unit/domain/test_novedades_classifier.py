"""
test_novedades_classifier.py — Tests unitarios para el clasificador de proveedores y novedades.
"""
import datetime
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.novedades_classifier import classify_provider

class TestClassifyProvider:
    """Verifica que la clasificación de proveedores sea quirúrgica y robusta."""

    def test_claro_fijo_under_columbus_operator(self):
        # Casos reales donde el operador es Columbus pero el servicio es Claro Fijo
        assert classify_provider("CLARO FIJO_DATOS", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CLARO_FIJO
        assert classify_provider("CLARO FIJO_INTERWAN", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CLARO_FIJO
        assert classify_provider("SERVICIO DE DATOS_CL", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CLARO_FIJO
        assert classify_provider("TELEVISION FIBRA OPTICA_CL", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CLARO_FIJO

    def test_lazus_cw_under_columbus_operator(self):
        # Lazus/CW normal
        assert classify_provider("LAZUS_DATOS", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CW
        assert classify_provider("LAZUS_VIDEO", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CW

    def test_movistar_and_ufinet_under_columbus_operator(self):
        # Movistar y Ufinet bajo operador Columbus
        assert classify_provider("MOVISTAR_DATOS", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.MOVISTAR_FIJO
        assert classify_provider("UFINET_DATOS", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.UFINET

    def test_competitors_ignored_under_columbus_operator(self):
        # Competidores u otros no incluidos en la conciliación deben dar None
        assert classify_provider("WOM_FIBRA OPTICA", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") is None
        assert classify_provider("SITA_42 UR", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") is None

    def test_generic_service_descriptions(self):
        # Descripciones genéricas dependen del nombre del operador
        assert classify_provider("SERVICIO DE DATOS", "COMUNICACION CELULAR SA COMCEL SA") == ProviderEnum.CLARO_FIJO
        assert classify_provider("SERVICIO DE DATOS", "CLARO FIJO") == ProviderEnum.CLARO_FIJO
        assert classify_provider("SERVICIO DE DATOS", "MOVISTAR COLOMBIA") == ProviderEnum.MOVISTAR_FIJO
        assert classify_provider("SERVICIO DE DATOS", "UFINET") == ProviderEnum.UFINET
        assert classify_provider("SERVICIO DE DATOS", "LAZUS COLOMBIA") == ProviderEnum.CW

    def test_generic_service_with_columbus_ignored(self):
        # Una descripción genérica bajo operador Columbus debe ser None para evitar asignación errónea a CW
        assert classify_provider("SERVICIO DE DATOS", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") is None
        assert classify_provider("FIBRA OPTICA", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") is None

    def test_mobile_infrastructure_isolation(self):
        # Exclusión genérica y determinística de infraestructura móvil (Requisito 5.A)
        assert classify_provider("CLARO MOVIL_FIBRA OPTICA", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") is None
        assert classify_provider("CLARO MOVIL_FIBRA OPTICA", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") is None
        assert classify_provider("MOVISTAR MOVIL_FIBRA OPTICA", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") is None
        assert classify_provider("MOVISTAR MOVIL_FIBRA OPTICA", "COLUMBUS NETWORKS DE COLOMBIA S.A.S.") is None
        assert classify_provider("FIBRA OPTICA", "CLARO MOVIL") is None
        assert classify_provider("FIBRA OPTICA", "MOVISTAR MOVIL") is None

        # Servicios fijos legítimos deben conservarse intactos
        assert classify_provider("CLARO FIJO_DATOS", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CLARO_FIJO
        assert classify_provider("SERVICIO DE FIBRA OPTICA_CL", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CLARO_FIJO
        assert classify_provider("MOVISTAR_DATOS", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.MOVISTAR_FIJO
        assert classify_provider("UFINET_DATOS", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.UFINET
        assert classify_provider("LAZUS_DATOS", "LIBERTY NETWORKS DE COLOMBIA S.A.S.") == ProviderEnum.CW


class TestClassifyNovedad:
    """Verifica que la clasificación de novedades maneje meses completos y prorrateos de forma correcta."""

    def test_mes_completo_normal(self):
        record = {
            "fecha_inicio_facturacion": datetime.date(2026, 4, 1),
            "fecha_final_facturacion": datetime.date(2026, 4, 30),
            "novedad": "Vigente",
            "dias_facturacion": 30
        }
        from src.domain.services.novedades_classifier import classify_novedad
        assert classify_novedad(record) == "MES_COMPLETO"

    def test_mes_completo_february_28_days(self):
        import datetime
        from src.domain.services.novedades_classifier import classify_novedad
        # Febrero de 28 días (mes completo)
        record = {
            "fecha_inicio_facturacion": datetime.date(2026, 2, 1),
            "fecha_final_facturacion": datetime.date(2026, 2, 28),
            "novedad": "Vigente",
            "dias_facturacion": 28
        }
        assert classify_novedad(record) == "MES_COMPLETO"

    def test_mes_completo_31_days(self):
        import datetime
        from src.domain.services.novedades_classifier import classify_novedad
        # Mes de 31 días (e.g. Diciembre)
        record = {
            "fecha_inicio_facturacion": datetime.date(2025, 12, 1),
            "fecha_final_facturacion": datetime.date(2025, 12, 31),
            "novedad": "Vigente",
            "dias_facturacion": 31
        }
        assert classify_novedad(record) == "MES_COMPLETO"

    def test_activation_parcial(self):
        import datetime
        from src.domain.services.novedades_classifier import classify_novedad
        # Activación parcial (inicia a partir del día 2)
        record = {
            "fecha_inicio_facturacion": datetime.date(2026, 4, 5),
            "fecha_final_facturacion": datetime.date(2026, 4, 30),
            "novedad": "Vigente",
            "dias_facturacion": 26
        }
        assert classify_novedad(record) == "ACTIVACION"

    def test_cancelation_parcial(self):
        import datetime
        from src.domain.services.novedades_classifier import classify_novedad
        # Cancelación parcial (finaliza a más tardar el 29)
        record = {
            "fecha_inicio_facturacion": datetime.date(2026, 4, 1),
            "fecha_final_facturacion": datetime.date(2026, 4, 15),
            "novedad": "Cancelación",
            "dias_facturacion": 15
        }
        assert classify_novedad(record) == "CANCELACION"

    def test_dual_movement_same_month(self):
        """Un servicio con inicio día 5 y finalización día 20 con novedad de cancelación es clasificado como ACTIVACION y CANCELACION."""
        from src.domain.services.novedades_classifier import classify_novedades
        record = {
            "fecha_inicio_facturacion": datetime.date(2026, 4, 5),
            "fecha_final_facturacion": datetime.date(2026, 4, 20),
            "novedad": "Cancelación",
            "dias_facturacion": 16
        }
        novedades = classify_novedades(record)
        assert "ACTIVACION" in novedades
        assert "CANCELACION" in novedades
        assert len(novedades) == 2

    def test_last_day_activation_not_partial(self):
        """Una activación en el último día comercial del mes (día 30) no genera días activos facturables en el mes actual."""
        from src.domain.services.novedades_classifier import classify_novedades
        record = {
            "fecha_inicio_facturacion": datetime.date(2026, 4, 30),
            "fecha_final_facturacion": datetime.date(2026, 4, 30),
            "novedad": "Vigente",
            "dias_facturacion": 1
        }
        # Inicia el día 30 (último día calendario), por lo que no es inicio a mitad de mes facturable en este periodo
        novedades = classify_novedades(record)
        assert "ACTIVACION" not in novedades

    def test_datetime_objects_and_null_safety(self):
        """Verifica que el clasificador acepte objetos datetime.datetime y sea seguro ante valores nulos."""
        from src.domain.services.novedades_classifier import classify_novedades
        dt_start = datetime.datetime(2026, 4, 5, 10, 30, 0)
        dt_end = datetime.datetime(2026, 4, 30, 23, 59, 59)
        record = {
            "fecha_inicio_facturacion": dt_start,
            "fecha_final_facturacion": dt_end,
            "novedad": None
        }
        novedades = classify_novedades(record)
        assert novedades == ["ACTIVACION"]

        # Registro sin fechas
        record_empty = {"novedad": "Vigente"}
        assert classify_novedades(record_empty) == ["OTRO"]

    def test_filter_and_group_backup_isolation(self):
        """Verifica que filter_and_group_backup particione estrictamente los 4 proveedores sin contaminación."""
        from src.domain.services.novedades_classifier import filter_and_group_backup
        mock_records = [
            {"descripcion_servicio": "CLARO FIJO_DATOS", "nombre_operador": "COLUMBUS", "fecha_inicio_facturacion": datetime.date(2026, 4, 1), "fecha_final_facturacion": datetime.date(2026, 4, 30), "novedad": "Vigente"},
            {"descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "COLUMBUS", "fecha_inicio_facturacion": datetime.date(2026, 4, 5), "fecha_final_facturacion": datetime.date(2026, 4, 30), "novedad": "Vigente"},
            {"descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "COLUMBUS", "fecha_inicio_facturacion": datetime.date(2026, 4, 1), "fecha_final_facturacion": datetime.date(2026, 4, 15), "novedad": "Cancelacion"},
            {"descripcion_servicio": "UFINET_DATOS", "nombre_operador": "COLUMBUS", "fecha_inicio_facturacion": datetime.date(2026, 4, 1), "fecha_final_facturacion": datetime.date(2026, 4, 30), "novedad": "Vigente"},
        ]
        grouped = filter_and_group_backup(mock_records)
        assert len(grouped[ProviderEnum.CLARO_FIJO]) == 1
        assert grouped[ProviderEnum.CLARO_FIJO][0]["tipo_novedad"] == "MES_COMPLETO"
        assert len(grouped[ProviderEnum.CW]) == 1
        assert grouped[ProviderEnum.CW][0]["tipo_novedad"] == "ACTIVACION"
        assert len(grouped[ProviderEnum.MOVISTAR_FIJO]) == 1
        assert grouped[ProviderEnum.MOVISTAR_FIJO][0]["tipo_novedad"] == "CANCELACION"
        assert len(grouped[ProviderEnum.UFINET]) == 1
        assert grouped[ProviderEnum.UFINET][0]["tipo_novedad"] == "MES_COMPLETO"


class TestMovementRecordContract:
    """Valida el contrato estandarizado de movimientos MovementRecord (Fase 4)."""

    def test_movement_record_creation_and_to_dict(self):
        from src.domain.services.novedades_classifier import MovementRecord
        record = MovementRecord(
            marquilla="MQ_TEST_001",
            nombre_tenedor="BANCO DE BOGOTA",
            tipo_novedad="ACTIVACION",
            fecha_original=datetime.date(2026, 4, 10),
            mes_periodo="CURR",
            dia_original=10,
            dia_comercial=10,
            infraestructura="SERVICIO DE DATOS",
            proveedor="CLARO_FIJO",
            valor_monetario=45230.50,
            dias_impactados=20,
            source="BACKUP_JD_CURRENT",
            contributes_to_calculation=True,
            motivo_calculo="Activación mes actual liquidada por 20 días activos (+45,230.50 COP)."
        )

        d = record.to_dict()
        assert d["marquilla"] == "MQ_TEST_001"
        assert d["nombre_tenedor"] == "BANCO DE BOGOTA"
        assert d["tipo_novedad"] == "ACTIVACION"
        assert d["fecha_original"] == "2026-04-10"
        assert d["mes_periodo"] == "CURR"
        assert d["dia_original"] == 10
        assert d["dia_comercial"] == 10
        assert d["infraestructura"] == "SERVICIO DE DATOS"
        assert d["proveedor"] == "CLARO_FIJO"
        assert d["valor_monetario"] == 45230.50
        assert d["dias_impactados"] == 20
        assert d["source"] == "BACKUP_JD_CURRENT"
        assert d["contributes_to_calculation"] is True
        assert "20 días activos" in d["motivo_calculo"]

    def test_movement_record_immutability(self):
        from src.domain.services.novedades_classifier import MovementRecord
        record = MovementRecord(
            marquilla="MQ_IMMUTABLE",
            nombre_tenedor="CLARO TEST",
            tipo_novedad="CANCELACION",
            fecha_original=datetime.date(2026, 4, 15),
            mes_periodo="CURR",
            dia_original=15,
            dia_comercial=15,
            infraestructura="DATOS",
            proveedor="CW",
            valor_monetario=12000.00,
            dias_impactados=15
        )
        import pytest
        with pytest.raises(Exception):
            record.valor_monetario = 99999.0


