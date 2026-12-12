"""Interfaz común para todos los proveedores de cotizaciones.

Un proveedor puede ser un adaptador de scraping (hoy) o la API de un bróker
con convenio (cuando la app se lance). El resto de la app no distingue.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable

from ..models import Cobertura, DatosCotizacion


class ProveedorNoDisponible(Exception):
    """El sitio cambió, no cotiza para estos datos, o la persona no completó un paso."""


def _sin_aviso(mensaje: str | None) -> None:
    pass


class Proveedor(ABC):
    #: id de la aseguradora (o del multicotizador) en app/data/aseguradoras.json
    aseguradora_id: str
    #: nombre para mostrar mientras cotiza
    nombre: str = ""
    #: segundos máximos para cotizar antes de abandonar (incluye esperar a la persona)
    timeout: float = 60.0

    def __init__(self) -> None:
        # El orquestador lo reemplaza para mostrar avisos en la pantalla, por
        # ejemplo "Resolvé el captcha en la ventana de La Caja". None = sin aviso.
        self.avisar: Callable[[str | None], None] = _sin_aviso

    @abstractmethod
    async def cotizar(self, datos: DatosCotizacion) -> list[Cobertura]:
        """Devuelve las coberturas ya normalizadas al esquema común."""
