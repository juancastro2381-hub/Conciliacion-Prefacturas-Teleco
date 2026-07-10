"""
StorageTypeEnum — Tipos de almacenamiento de archivos soportados.
Diseñado para escalar sin modificar el modelo (LOCAL → S3/MINIO en Fase 3+).
"""
from enum import Enum


class StorageTypeEnum(str, Enum):
    """Tipo de almacenamiento para archivos subidos."""

    LOCAL = "LOCAL"
    S3 = "S3"
    MINIO = "MINIO"
