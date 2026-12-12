"""Interfaz común para todos los proveedores de cotizaciones.

Un proveedor puede ser un adaptador de scraping (hoy) o la API de un bróker
con convenio (cuando la app se lance). El resto de la app no distingue.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Cobertura, DatosCotizacion


class ProveedorNoDisponible(Exception):
    """El sitio cambió, pidió captcha, o no cotiza para estos datos."""


class Proveedor(ABC):
    #: id de la aseguradora en app/data/aseguradoras.json
    aseguradora_id: str
    #: segundos máximos para cotizar antes de abandonar
    timeout: float = 60.0

    @abstractmethod
    async def cotizar(self, datos: DatosCotizacion) -> list[Cobertura]:
        """Devuelve las coberturas ya normalizadas al esquema común."""
