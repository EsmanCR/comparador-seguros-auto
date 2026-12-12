"""Perfil de contacto de quien usa la app, guardado SOLO en esta compu.

Algunos cotizadores piden email, teléfono, etc. antes de mostrar el precio.
En modo asistido la app los completa desde perfil.json (que no se sube a git).
Si un dato falta, la app pausa y te pide que lo completes a mano en la ventana.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

RUTA_PERFIL = Path(__file__).resolve().parent.parent / "perfil.json"


class Perfil(BaseModel):
    nombre: Optional[str] = None
    apellido: Optional[str] = None
    email: Optional[str] = None
    telefono_area: Optional[str] = None   # ej. "11"
    telefono_numero: Optional[str] = None  # ej. "12345678"
    fecha_nacimiento: Optional[date] = None
    genero: Optional[str] = None  # "F", "M" o "X"
    acepta_promociones: bool = False


def cargar_perfil(ruta: Path = RUTA_PERFIL) -> Perfil:
    if not ruta.exists():
        return Perfil()
    return Perfil(**json.loads(ruta.read_text(encoding="utf-8")))


def edad(nacimiento: date, hoy: date | None = None) -> int:
    hoy = hoy or date.today()
    return hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))
