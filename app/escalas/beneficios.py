"""Escala de beneficios: puntaje de 0 a 100 por póliza.

Puntaje = puntos base del tipo de cobertura + puntos por extras (tope 100).
Los valores son un punto de partida para ajustar.
"""
from __future__ import annotations

from ..models import Cobertura, Extra, TipoCobertura

PUNTOS_BASE = {
    TipoCobertura.rc: 10,
    TipoCobertura.terceros_basico: 25,
    TipoCobertura.terceros_completo: 40,
    TipoCobertura.terceros_completo_plus: 50,
    # Todo riesgo con franquicia: entre 60 y 75 según la franquicia (ver abajo).
    TipoCobertura.todo_riesgo_franquicia: 60,
    TipoCobertura.todo_riesgo_sin_franquicia: 80,
}

PUNTOS_EXTRA = {
    Extra.grua_300km: 4,
    Extra.auto_sustituto: 4,
    Extra.paises_limitrofes: 3,
    Extra.ruedas_cerraduras: 3,
    Extra.reposicion_0km: 3,
    Extra.asistencia_legal_viajero: 3,
    # Granizo y cristales ya vienen incluidos desde "terceros completo plus".
    Extra.granizo: 5,
    Extra.cristales: 3,
}

_INCLUYEN_GRANIZO_Y_CRISTALES = {
    TipoCobertura.terceros_completo_plus,
    TipoCobertura.todo_riesgo_franquicia,
    TipoCobertura.todo_riesgo_sin_franquicia,
}


def porcentaje_franquicia(c: Cobertura) -> float | None:
    if c.franquicia is None or not c.suma_asegurada:
        return None
    return 100 * c.franquicia / c.suma_asegurada


def puntos_base(c: Cobertura) -> int:
    base = PUNTOS_BASE[c.tipo]
    if c.tipo == TipoCobertura.todo_riesgo_franquicia:
        pct = porcentaje_franquicia(c)
        if pct is not None:
            # 1 % o menos de franquicia => 75 puntos; 6 % o más => 60.
            pct = min(max(pct, 1.0), 6.0)
            base = round(75 - (pct - 1.0) * 3)
    return base


def puntaje_beneficios(c: Cobertura) -> int:
    total = puntos_base(c)
    for extra in set(c.extras):
        if extra in (Extra.granizo, Extra.cristales) and c.tipo in _INCLUYEN_GRANIZO_Y_CRISTALES:
            continue
        total += PUNTOS_EXTRA[extra]
    return min(total, 100)
