"""Preguntas iniciales para sugerir un tipo de cobertura.

La sugerencia es un punto de partida: la lista de resultados igual muestra
todas las opciones, solo marca y ordena primero las del nivel sugerido.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from .models import NOMBRES_COBERTURA, TipoCobertura


class ValorAuto(str, Enum):
    bajo = "bajo"      # auto viejo o de poco valor
    medio = "medio"
    alto = "alto"      # 0 km, alta gama o muy reciente


class Prioridad(str, Enum):
    precio = "precio"
    equilibrio = "equilibrio"
    cobertura = "cobertura"


PREGUNTAS = [
    {
        "id": "valor_auto",
        "texto": "¿Cuánto vale tu auto, más o menos?",
        "opciones": [
            {"valor": "bajo", "texto": "Poco: es un auto viejo o económico"},
            {"valor": "medio", "texto": "Un valor intermedio"},
            {"valor": "alto", "texto": "Mucho: es 0 km, muy nuevo o de alta gama"},
        ],
    },
    {
        "id": "prendado",
        "texto": "¿Está prendado o lo estás pagando en cuotas?",
        "opciones": [
            {"valor": True, "texto": "Sí"},
            {"valor": False, "texto": "No"},
        ],
    },
    {
        "id": "podria_reponerlo",
        "texto": "Si mañana te lo roban o lo chocás, ¿podrías reponerlo sin el seguro?",
        "opciones": [
            {"valor": True, "texto": "Sí, sin mucho problema"},
            {"valor": False, "texto": "No, sería un golpe fuerte"},
        ],
    },
    {
        "id": "zona_granizo",
        "texto": "¿Dejás el auto en la calle o vivís en una zona donde cae granizo seguido?",
        "opciones": [
            {"valor": True, "texto": "Sí"},
            {"valor": False, "texto": "No, duerme en garage y no suele granizar"},
        ],
    },
    {
        "id": "prioridad",
        "texto": "¿Qué te importa más?",
        "opciones": [
            {"valor": "precio", "texto": "Pagar lo menos posible"},
            {"valor": "equilibrio", "texto": "Un equilibrio entre precio y cobertura"},
            {"valor": "cobertura", "texto": "Estar bien cubierto aunque cueste más"},
        ],
    },
]


class Respuestas(BaseModel):
    valor_auto: ValorAuto
    prendado: bool
    podria_reponerlo: bool
    zona_granizo: bool
    prioridad: Prioridad


class Sugerencia(BaseModel):
    tipo: TipoCobertura
    nombre: str
    motivos: list[str]


_ORDEN = list(TipoCobertura)


def _subir(tipo: TipoCobertura, minimo: TipoCobertura) -> TipoCobertura:
    return tipo if _ORDEN.index(tipo) >= _ORDEN.index(minimo) else minimo


def sugerir(r: Respuestas) -> Sugerencia:
    motivos: list[str] = []

    # Punto de partida según el valor del auto.
    base = {
        ValorAuto.bajo: TipoCobertura.terceros_basico,
        ValorAuto.medio: TipoCobertura.terceros_completo,
        ValorAuto.alto: TipoCobertura.todo_riesgo_franquicia,
    }[r.valor_auto]
    tipo = base
    motivos.append(f"Por el valor del auto, el punto de partida es {NOMBRES_COBERTURA[base].lower()}.")

    if r.prendado:
        tipo = _subir(tipo, TipoCobertura.todo_riesgo_franquicia)
        motivos.append("Si está prendado, el acreedor normalmente exige todo riesgo.")

    if not r.podria_reponerlo:
        tipo = _subir(tipo, TipoCobertura.terceros_completo)
        motivos.append("Como no podrías reponerlo, conviene cubrir robo y destrucción total.")

    if r.zona_granizo and _ORDEN.index(tipo) < _ORDEN.index(TipoCobertura.terceros_completo_plus):
        tipo = TipoCobertura.terceros_completo_plus
        motivos.append("Por el riesgo de granizo, conviene sumar granizo y cristales.")

    if r.prioridad == Prioridad.precio and not r.prendado:
        # Bajamos un escalón, pero nunca por debajo de terceros completo
        # si la persona no podría reponer el auto.
        piso = TipoCobertura.terceros_completo if not r.podria_reponerlo else TipoCobertura.rc
        idx = max(_ORDEN.index(tipo) - 1, _ORDEN.index(piso))
        if idx < _ORDEN.index(tipo):
            tipo = _ORDEN[idx]
            motivos.append("Como priorizás el precio, bajamos un escalón.")
    elif r.prioridad == Prioridad.cobertura and tipo != TipoCobertura.todo_riesgo_sin_franquicia:
        tipo = _ORDEN[_ORDEN.index(tipo) + 1]
        motivos.append("Como priorizás la cobertura, subimos un escalón.")

    return Sugerencia(tipo=tipo, nombre=NOMBRES_COBERTURA[tipo], motivos=motivos)
