"""Escala de reputación: puntaje de 0 a 100 por aseguradora.

Los datos están en app/data/aseguradoras.json. Cada criterio vale de 0 a 100
o es null si todavía no se relevó. El puntaje se calcula solo con los criterios
que tienen dato, re-ponderando, y se marca como "parcial" si falta alguno.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

RUTA_DATOS = Path(__file__).resolve().parent.parent / "data" / "aseguradoras.json"

PESOS = {
    "solidez_financiera": 0.30,
    "situacion_regulatoria": 0.20,
    "tamanio_trayectoria": 0.15,
    "atencion_siniestros": 0.25,
    "canales_servicio": 0.10,
}

# Estados regulatorios que excluyen a la aseguradora de los resultados.
ESTADOS_EXCLUIDOS = {"revocada", "liquidada", "inhibicion_general"}


class Aseguradora(BaseModel):
    id: str
    nombre: str
    sitio: str
    estado_regulatorio: str = "sin_verificar"
    participacion_automotor_pct: Optional[float] = None
    criterios: dict[str, Optional[float]] = {}
    fuentes: list[str] = []


class Reputacion(BaseModel):
    puntaje: Optional[int]  # 0-100, None si no hay ningún dato
    estrellas: Optional[float]  # 1 a 5
    parcial: bool
    detalle: dict[str, Optional[float]]
    excluida: bool
    estado_regulatorio: str


def puntaje_tamanio(participacion_pct: float) -> float:
    """Escala logarítmica: 10 % de participación o más = 100."""
    return min(100.0, 100 * math.log1p(participacion_pct) / math.log1p(10))


@lru_cache
def cargar_aseguradoras() -> dict[str, Aseguradora]:
    datos = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))
    return {a["id"]: Aseguradora(**a) for a in datos["aseguradoras"]}


def calcular(a: Aseguradora, criterios_fuente: dict[str, float] | None = None) -> Reputacion:
    """`criterios_fuente`: criterios que aporta un multicotizador; solo completan los que faltan."""
    detalle = {k: a.criterios.get(k) for k in PESOS}
    for k, v in (criterios_fuente or {}).items():
        if k in detalle and detalle[k] is None:
            detalle[k] = v
    if detalle["tamanio_trayectoria"] is None and a.participacion_automotor_pct is not None:
        detalle["tamanio_trayectoria"] = round(puntaje_tamanio(a.participacion_automotor_pct), 1)

    con_dato = {k: v for k, v in detalle.items() if v is not None}
    if con_dato:
        peso_total = sum(PESOS[k] for k in con_dato)
        puntaje = round(sum(PESOS[k] * v for k, v in con_dato.items()) / peso_total)
        estrellas = round(1 + 4 * puntaje / 100, 1)
    else:
        puntaje = estrellas = None

    return Reputacion(
        puntaje=puntaje,
        estrellas=estrellas,
        parcial=len(con_dato) < len(PESOS),
        detalle=detalle,
        excluida=a.estado_regulatorio in ESTADOS_EXCLUIDOS,
        estado_regulatorio=a.estado_regulatorio,
    )
