"""Registro de proveedores activos, orquestador en paralelo y seguimiento de búsquedas."""
from __future__ import annotations

import asyncio
import os
import time
import uuid
from dataclasses import dataclass, field

from ..models import DatosCotizacion, ResultadoProveedor
from .base import Proveedor


def proveedores_activos() -> list[Proveedor]:
    if os.environ.get("COMPARADOR_DEMO") == "1":
        from .demo import proveedores_demo

        return proveedores_demo()
    # Adaptadores reales (modo asistido). Ver app/proveedores/scraping/ y RELEVAMIENTO.md.
    from .scraping.comparaencasa import ComparaEnCasa
    from .scraping.lacaja import LaCaja

    return [ComparaEnCasa(), LaCaja()]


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


# --- búsquedas en curso ----------------------------------------------------
# Una búsqueda puede tardar minutos (la persona resuelve captchas), así que la
# pantalla la sigue consultando y muestra los avisos de cada proveedor.


@dataclass
class EstadoProveedor:
    id: str
    nombre: str
    estado: str = "cotizando"  # cotizando | esperando_vos | listo | error
    aviso: str | None = None
    resultado: ResultadoProveedor | None = None


@dataclass
class Busqueda:
    id: str
    proveedores: dict[str, EstadoProveedor] = field(default_factory=dict)
    terminada: bool = False


BUSQUEDAS: dict[str, Busqueda] = {}


def iniciar_busqueda(datos: DatosCotizacion, proveedores: list[Proveedor] | None = None) -> Busqueda:
    proveedores = proveedores_activos() if proveedores is None else proveedores
    b = Busqueda(id=uuid.uuid4().hex[:12])
    for p in proveedores:
        estado = EstadoProveedor(id=p.aseguradora_id, nombre=p.nombre or p.aseguradora_id)
        b.proveedores[p.aseguradora_id] = estado

        def avisar(mensaje: str | None, estado: EstadoProveedor = estado) -> None:
            estado.aviso = mensaje
            if estado.estado in ("cotizando", "esperando_vos"):
                estado.estado = "esperando_vos" if mensaje else "cotizando"

        p.avisar = avisar
    BUSQUEDAS[b.id] = b

    async def correr_todo() -> None:
        async def uno(p: Proveedor) -> None:
            r = await _correr(p, datos)
            e = b.proveedores[p.aseguradora_id]
            e.resultado, e.aviso = r, None
            e.estado = "listo" if r.ok else "error"

        await asyncio.gather(*(uno(p) for p in proveedores))
        b.terminada = True

    asyncio.get_running_loop().create_task(correr_todo())
    return b
