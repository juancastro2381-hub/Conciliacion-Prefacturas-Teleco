"""
audit_encoding — Normalización determinista de mensajes de auditoría según el encoding
del servidor PostgreSQL en tiempo de ejecución.

Preserva texto en español soportado por WIN1252 (tildes, ñ, Ñ, ü, ¿, ¡, °) y sustituye
exclusivamente caracteres no representables (como flechas Unicode '→', '←') por
equivalentes ASCII legibles antes de persistir en `comparison_logs.message`.
"""
from __future__ import annotations

import logging
import unicodedata
from weakref import WeakKeyDictionary

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

PG_ENCODING_TO_PYTHON_CODEC: dict[str, str] = {
    "UTF8": "utf-8",
    "UTF-8": "utf-8",
    "UNICODE": "utf-8",
    "WIN1252": "cp1252",
    "CP1252": "cp1252",
    "LATIN1": "latin-1",
    "ISO_8859_1": "latin-1",
    "SQL_ASCII": "ascii",
    "ASCII": "ascii",
}

UNICODE_TO_ASCII_FALLBACKS: dict[str, str] = {
    "→": "->",
    "←": "<-",
    "↔": "<->",
    "⇒": "=>",
    "⇐": "<=",
    "⇔": "<=>",
    "≤": "<=",
    "≥": ">=",
    "≠": "!=",
    "≈": "~=",
    "—": "--",
    "–": "-",
    "…": "...",
    "•": "*",
    "✓": "[OK]",
    "✔": "[OK]",
    "✅": "[OK]",
    "✗": "[X]",
    "✘": "[X]",
    "❌": "[X]",
    "⚠": "[WARN]",
    "\u00a0": " ",
}

_ENGINE_ENCODING_CACHE: WeakKeyDictionary[object, str] = WeakKeyDictionary()


def clear_encoding_cache() -> None:
    """Limpia la caché de encoding por engine (útil en pruebas con múltiples BDs)."""
    _ENGINE_ENCODING_CACHE.clear()


def _resolve_codec(db_encoding: str | None) -> str:
    if not db_encoding:
        return "utf-8"
    normalized = db_encoding.strip().upper()
    if normalized in PG_ENCODING_TO_PYTHON_CODEC:
        return PG_ENCODING_TO_PYTHON_CODEC[normalized]
    if normalized.startswith("WIN"):
        return f"cp{normalized[3:]}"
    return normalized.lower()


def normalize_audit_message_for_encoding(message: str, db_encoding: str | None) -> str:
    """
    Normaliza `message` para garantizar compatibilidad estricta con `db_encoding`
    sin descartar silenciosamente contenido útil.
    """
    if not message:
        return message

    codec = _resolve_codec(db_encoding)
    if codec == "utf-8":
        return message

    try:
        message.encode(codec)
        return message
    except UnicodeEncodeError:
        pass

    parts: list[str] = []
    for ch in message:
        try:
            ch.encode(codec)
            parts.append(ch)
            continue
        except UnicodeEncodeError:
            pass

        if ch in UNICODE_TO_ASCII_FALLBACKS:
            parts.append(UNICODE_TO_ASCII_FALLBACKS[ch])
            continue

        decomposed = unicodedata.normalize("NFKD", ch)
        filtered = "".join(
            sub for sub in decomposed if not unicodedata.combining(sub)
        )
        if filtered:
            try:
                filtered.encode(codec)
                parts.append(filtered)
                continue
            except UnicodeEncodeError:
                pass

        parts.append(f"[U+{ord(ch):04X}]")

    return "".join(parts)


async def get_session_server_encoding(session: AsyncSession) -> str:
    """
    Consulta en tiempo de ejecución el `server_encoding` real del servidor PostgreSQL.
    Retorna 'UTF8' para dialectos no PostgreSQL (ej. SQLite en pruebas unitarias).
    """
    bind = session.get_bind() if hasattr(session, "get_bind") else None
    if bind is not None:
        cached = _ENGINE_ENCODING_CACHE.get(bind)
        if cached is not None:
            return cached

    dialect_name = ""
    if bind is not None and getattr(bind, "dialect", None) is not None:
        dialect_name = (bind.dialect.name or "").lower()

    if dialect_name and not dialect_name.startswith("postgresql"):
        encoding = "UTF8"
        _ENGINE_ENCODING_CACHE[bind] = encoding
        return encoding

    try:
        result = await session.execute(text("SELECT current_setting('server_encoding')"))
        raw = result.scalar_one_or_none()
        encoding = str(raw).strip().upper() if raw else "UTF8"
        if bind is not None:
            _ENGINE_ENCODING_CACHE[bind] = encoding
        return encoding
    except Exception as exc:
        logger.debug("No se pudo consultar server_encoding (%s); usando fallback UTF8.", exc)
        return "UTF8"


async def prepare_audit_message(session: AsyncSession, message: str) -> str:
    """Resuelve el encoding real de la sesión BD y normaliza el mensaje de auditoría."""
    encoding = await get_session_server_encoding(session)
    return normalize_audit_message_for_encoding(message, encoding)
