from fastapi import APIRouter, HTTPException

from services.catalogo_service import listar_motivos_improductivos

router = APIRouter(prefix="/api/catalogo", tags=["Catálogo"])


@router.get("/motivos-improductivos")
def api_motivos_improductivos():
    """Motivos improductivos activos (ADR 16 D-7, C-7). Error de BD → 409, nunca una lista vacía."""
    motivos = listar_motivos_improductivos()
    if motivos is None:
        raise HTTPException(status_code=409, detail={
            "ok": False,
            "modo": "ERROR_BD_CATALOGO",
            "mensaje": "No se pudo leer el catálogo de actividades en BD; intente de nuevo.",
        })
    return {"ok": True, "motivos": motivos}
