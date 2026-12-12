"""Registro de proveedores activos y orquestador en paralelo."""
from __future__ import annotations

import asyncio
import os
import time

from ..models import DatosCotizacion, ResultadoProveedor
from .base import Proveedor


def proveedores_activos() -> list[Proveedor]:
    activos: list[Proveedor] = []
    # Los adaptadores de scraping se suman acá a medida que se implementan
    # y se prueban contra el sitio real. Ver app/proveedores/scraping/.
    if os.environ.get("COMPARADOR_DEMO") == "1":
        from .demo import proveedores_demo

        activos.extend(proveedores_demo())
    return activos


async def _correr(p: Proveedor, datos: DatosCotizacion) -> ResultadoProveedor:
    inicio = time.monotonic()
    try:
        coberturas = await asyncio.wait_for(p.cotizar(datos), timeout=p.timeout)
        return ResultadoProveedor(
            aseguradora_id=p.aseguradora_id, ok=True, coberturas=coberturas,
            segundos=round(time.monotonic() - inicio, 1),
        )
    except Exception as e:  # un proveedor que falla no frena al resto
        mensaje = "Tardó demasiado" if isinstance(e, asyncio.TimeoutError) else str(e) or type(e).__name__
        return ResultadoProveedor(
            aseguradora_id=p.aseguradora_id, ok=False, error=mensaje,
            segundos=round(time.monotonic() - inicio, 1),
        )


async def cotizar_todos(datos: DatosCotizacion, proveedores: list[Proveedor] | None = None) -> list[ResultadoProveedor]:
    proveedores = proveedores_activos() if proveedores is None else proveedores
    return list(await asyncio.gather(*(_correr(p, datos) for p in proveedores)))
