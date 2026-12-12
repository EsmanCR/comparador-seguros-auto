"""Proveedores de DEMOSTRACIÓN con precios inventados.

Solo para probar la interfaz mientras no hay adaptadores reales.
Se activan con COMPARADOR_DEMO=1 y la pantalla los marca como DEMO.
Ningún número de acá es una cotización real.
"""
from __future__ import annotations

from datetime import date

from ..models import Cobertura, DatosCotizacion, Extra, TipoCobertura
from .base import Proveedor


class ProveedorDemo(Proveedor):
    timeout = 5

    def __init__(self, aseguradora_id: str, factor: float):
        super().__init__()
        self.nombre = aseguradora_id
        self.aseguradora_id = aseguradora_id
        self.factor = factor

    async def cotizar(self, datos: DatosCotizacion) -> list[Cobertura]:
        antiguedad = max(date.today().year - datos.anio, 0)
        suma = max(30_000_000 * (0.9 ** antiguedad), 3_000_000)
        base = suma * 0.0035 * self.factor
        demo = "[DEMO] "
        return [
            Cobertura(aseguradora_id=self.aseguradora_id, nombre_plan=demo + "Terceros completo",
                      tipo=TipoCobertura.terceros_completo, precio_mensual=round(base),
                      suma_asegurada=round(suma), extras=[Extra.grua_300km],
                      condiciones=["Precio inventado para probar la pantalla"]),
            Cobertura(aseguradora_id=self.aseguradora_id, nombre_plan=demo + "Terceros completo plus",
                      tipo=TipoCobertura.terceros_completo_plus, precio_mensual=round(base * 1.25),
                      suma_asegurada=round(suma), extras=[Extra.grua_300km, Extra.paises_limitrofes],
                      condiciones=["Precio inventado para probar la pantalla"]),
            Cobertura(aseguradora_id=self.aseguradora_id, nombre_plan=demo + "Todo riesgo",
                      tipo=TipoCobertura.todo_riesgo_franquicia, precio_mensual=round(base * 2.1),
                      suma_asegurada=round(suma), franquicia=round(suma * 0.02 * self.factor),
                      extras=[Extra.grua_300km, Extra.auto_sustituto],
                      condiciones=["Precio inventado para probar la pantalla"]),
        ]


def proveedores_demo() -> list[Proveedor]:
    return [ProveedorDemo("sancor", 1.0), ProveedorDemo("la_caja", 0.93), ProveedorDemo("mapfre", 1.08)]
