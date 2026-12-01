"""Compatibilidad para la interfaz: expone el motor de app.main."""
from app.main import (
    CALIDADES_MP3,
    CALIDADES_VIDEO,
    NAVEGADORES,
    descargar,
    obtener_preview,
)

__all__ = [
    "CALIDADES_MP3",
    "CALIDADES_VIDEO",
    "NAVEGADORES",
    "descargar",
    "obtener_preview",
]
