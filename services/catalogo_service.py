from __future__ import annotations

from db.conexion import dtbSmartFactory
from services.marcajes_service import limpiar_sql


# Catálogo genérico smartfactory.catalogo (docs/ai/16-adr-tipo-actividad.md, D-1, C-1).
ACTIVIDAD_IMPRODUCTIVA = "ACTIVIDAD_IMPRODUCTIVA"


def es_actividad_improductiva(actividad: str) -> bool | None:
    """
    C-2 (ADR 16): la actividad es improductiva si es un código activo del catálogo.
    True = una fila; False = ninguna (catálogo vacío o motivo inactivo); None = error de BD.
    La comparación se hace en SQL para usar la intercalación de MySQL. Sin caché.
    """
    query = f"""
        SELECT 1
        FROM smartfactory.catalogo
        WHERE tipoCatalogo = '{ACTIVIDAD_IMPRODUCTIVA}'
          AND activo = 1
          AND codigo = '{limpiar_sql(actividad)}'
        LIMIT 1
    """
    filas = dtbSmartFactory(query).consultaSmartFactory()
    if filas is None:
        return None
    return bool(filas)


def listar_motivos_improductivos() -> list[dict[str, str]] | None:
    """
    Motivos activos de ACTIVIDAD_IMPRODUCTIVA, por orden y código (ADR 16 D-7, C-7).
    Lista vacía = catálogo vacío; None = error de BD (nunca se confunde con la lista vacía).
    """
    query = f"""
        SELECT codigo, descripcion
        FROM smartfactory.catalogo
        WHERE tipoCatalogo = '{ACTIVIDAD_IMPRODUCTIVA}'
          AND activo = 1
        ORDER BY orden, codigo
    """
    filas = dtbSmartFactory(query).consultaSmartFactory()
    if filas is None:
        return None
    return [{"codigo": codigo, "descripcion": descripcion} for codigo, descripcion in filas]
