"""Modelos de datos compartidos por toda la app."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Uso(str, Enum):
    particular = "particular"
    comercial = "comercial"
    aplicaciones = "aplicaciones"  # Uber, Cabify, DiDi, etc.


class TipoCobertura(str, Enum):
    """Niveles base de la escala de beneficios (de menor a mayor)."""

    rc = "rc"                                  # A. Responsabilidad civil
    terceros_basico = "terceros_basico"        # B. RC + robo/incendio total
    terceros_completo = "terceros_completo"    # C. + robo/incendio parcial, destrucción total
    terceros_completo_plus = "terceros_completo_plus"  # C+. + granizo y cristales
    todo_riesgo_franquicia = "todo_riesgo_franquicia"  # D. daños propios con franquicia
    todo_riesgo_sin_franquicia = "todo_riesgo_sin_franquicia"  # D+.


NOMBRES_COBERTURA = {
    TipoCobertura.rc: "Responsabilidad civil",
    TipoCobertura.terceros_basico: "Terceros básico",
    TipoCobertura.terceros_completo: "Terceros completo",
    TipoCobertura.terceros_completo_plus: "Terceros completo con granizo y cristales",
    TipoCobertura.todo_riesgo_franquicia: "Todo riesgo con franquicia",
    TipoCobertura.todo_riesgo_sin_franquicia: "Todo riesgo sin franquicia",
}


class Extra(str, Enum):
    grua_300km = "grua_300km"
    auto_sustituto = "auto_sustituto"
    paises_limitrofes = "paises_limitrofes"
    ruedas_cerraduras = "ruedas_cerraduras"
    reposicion_0km = "reposicion_0km"
    asistencia_legal_viajero = "asistencia_legal_viajero"
    granizo = "granizo"
    cristales = "cristales"


class DatosCotizacion(BaseModel):
    """Formulario único: se pide una vez y cada adaptador lo traduce."""

    marca: str
    modelo: str
    version: str = ""
    anio: int = Field(ge=1980, le=2100)
    es_0km: bool = False
    gnc: bool = False
    uso: Uso = Uso.particular
    codigo_postal: str = Field(min_length=4, max_length=8)
    localidad: str = ""
    fecha_nacimiento: date
    sexo: Optional[str] = None          # algunas aseguradoras lo piden
    estado_civil: Optional[str] = None  # idem
    guarda_garage: Optional[bool] = None
    hijos_menores_conducen: Optional[bool] = None


class Cobertura(BaseModel):
    """Una opción de póliza devuelta por un proveedor, ya normalizada."""

    aseguradora_id: str
    nombre_plan: str  # nombre comercial del plan (ej. "Plan C Plus")
    tipo: TipoCobertura
    precio_mensual: float  # en pesos
    suma_asegurada: Optional[float] = None
    franquicia: Optional[float] = None  # en pesos; None si no aplica
    extras: list[Extra] = []
    condiciones: list[str] = []  # texto libre: requisitos, exclusiones, etc.
    url_contratar: Optional[str] = None
    #: nombre de la aseguradora tal como lo informa la fuente (útil si no está en aseguradoras.json)
    aseguradora_nombre: Optional[str] = None
    #: criterios de reputación (0-100) que aporta la fuente, para completar los que falten
    criterios_reputacion: dict[str, float] = {}
    #: de dónde salieron los criterios_reputacion
    fuente_reputacion: Optional[str] = None


class ResultadoProveedor(BaseModel):
    aseguradora_id: str
    ok: bool
    coberturas: list[Cobertura] = []
    error: Optional[str] = None
    segundos: float = 0.0
