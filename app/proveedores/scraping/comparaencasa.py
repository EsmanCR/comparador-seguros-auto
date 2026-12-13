"""Adaptador de ComparaEnCasa (multicotizador, unas 25 aseguradoras).

Relevado el 12 y 13/12/2026 en https://www.comparaencasa.com/seguros-de-auto/cotizador/

Formulario (una sola página):
- Desplegables "chosen" (jQuery) sobre <select>: car_brand, year, car_model, car_version.
- Radios: is_zero_km (1/0), has_gnc (1/0), car_use (u = apps / p = particular),
  gender (M/F), allow_promotion_email (1/0).
- Campos: zip_code, age, email.
- Botón "Comparar": al tocarlo se aceptan sus términos y condiciones.

Resultados: antes de mostrarlos aparece un captcha de Cloudflare que resuelve
la persona. Después la página consulta /resultados/obtener/... por aseguradora;
se leen esas respuestas JSON (ver comparaencasa_parser.py).
"""
from __future__ import annotations

import asyncio
import time

from ...models import Cobertura, DatosCotizacion, Uso
from ...perfil import edad
from ..base import ProveedorNoDisponible
from . import comparaencasa_parser
from .navegador import ProveedorScraping

ELEGIR_OPCION_JS = """
([name, buscado, exacto]) => {
  const s = document.querySelector(`select[name=${name}]`);
  if (!s) return null;
  const norm = (t) => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase().trim();
  const b = norm(buscado);
  const ops = [...s.options].filter(o => o.value);
  const o = ops.find(o => norm(o.text) === b) || (!exacto && ops.find(o => norm(o.text).includes(b)));
  if (!o) return ops.map(o => o.text);
  s.value = o.value;
  if (window.jQuery) jQuery(s).trigger('change').trigger('chosen:updated');
  else s.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
}
"""

#: segundos sin respuestas nuevas para dar por terminada la carga de resultados
SILENCIO = 12
#: máximo de segundos esperando resultados después del captcha
MAX_RESULTADOS = 120


class ComparaEnCasa(ProveedorScraping):
    aseguradora_id = "comparaencasa"
    nombre = "ComparaEnCasa"
    url_cotizador = "https://www.comparaencasa.com/seguros-de-auto/cotizador/"

    async def _elegir(self, page, campo: str, texto: str, exacto: bool = False, que: str = "") -> None:
        # Espera a que el desplegable tenga opciones (se cargan según el anterior).
        await page.wait_for_function(
            f"() => document.querySelectorAll('select[name={campo}] option[value]:not([value=\"\"])').length > 0"
        )
        r = await page.evaluate(ELEGIR_OPCION_JS, [campo, texto, exacto])
        if r is True:
            return

        async def elegido() -> bool:
            return bool(await page.evaluate(f"() => document.querySelector('select[name={campo}]').value"))

        await self.esperar_persona(page, f"Elegí {que or campo} en la ventana de ComparaEnCasa", elegido)

    async def _marcar(self, page, nombre: str, valor: str) -> None:
        await page.evaluate(
            "([n, v]) => { const r = document.querySelector(`input[name=${n}][value=\"${v}\"]`); if (r) r.click(); }",
            [nombre, valor],
        )

    async def completar_y_leer(self, page, datos: DatosCotizacion) -> list[Cobertura]:
        if datos.uso == Uso.comercial:
            raise ProveedorNoDisponible("ComparaEnCasa no cotiza uso comercial online")

        # Se escuchan desde ya las respuestas con resultados.
        respuestas: list[dict] = []
        ultima = {"t": 0.0}

        async def al_responder(resp) -> None:
            if "/resultados/obtener/" in resp.url and resp.ok:
                try:
                    respuestas.append(await resp.json())
                    ultima["t"] = time.monotonic()
                except Exception:
                    pass

        page.on("response", lambda r: asyncio.ensure_future(al_responder(r)))

        await page.wait_for_selector("select[name=car_brand]", state="attached")
        await self._elegir(page, "car_brand", datos.marca, exacto=True, que="la marca")
        await self._elegir(page, "year", str(datos.anio), exacto=True, que="el año")
        await self._elegir(page, "car_model", datos.modelo, que="el modelo")
        await self._elegir(page, "car_version", datos.version or "\0", que="la versión exacta")

        await self._marcar(page, "is_zero_km", "1" if datos.es_0km else "0")
        await self._marcar(page, "has_gnc", "1" if datos.gnc else "0")
        await self._marcar(page, "car_use", "u" if datos.uso == Uso.aplicaciones else "p")

        await page.locator("input[name=zip_code]").fill(datos.codigo_postal)
        await page.locator("input[name=age]").wait_for(state="visible")
        await page.locator("input[name=age]").fill(str(edad(datos.fecha_nacimiento)))

        genero = datos.sexo or self.perfil.genero
        if genero in ("M", "F"):
            await self._marcar(page, "gender", genero)
        else:
            async def genero_elegido() -> bool:
                return await page.locator("input[name=gender]:checked").count() > 0

            await self.esperar_persona(page, "Elegí el género en la ventana de ComparaEnCasa", genero_elegido)

        await self.completar_o_pedir(page, "input[name=email]", self.perfil.email, "tu email")
        await self._marcar(page, "allow_promotion_email", "1" if self.perfil.acepta_promociones else "0")

        await page.locator("button:has-text('Comparar'), input[type=submit][value*='Comparar']").first.click()
        await page.wait_for_url("**/resultados/**", timeout=60_000)

        # Captcha de Cloudflare: lo resuelve la persona; listo cuando llegan resultados.
        await page.wait_for_timeout(3000)
        if not respuestas:
            # El widget de Cloudflare puede no ser visible desde la página (shadow DOM),
            # así que si todavía no hay resultados se avisa igual.
            async def llegaron() -> bool:
                return bool(respuestas)

            await self.esperar_persona(
                page, "Resolvé el captcha (\"Verifique que es un ser humano\") en la ventana de ComparaEnCasa", llegaron
            )

        # Se espera a que dejen de llegar resultados.
        inicio = time.monotonic()
        while time.monotonic() - inicio < MAX_RESULTADOS:
            if respuestas and time.monotonic() - ultima["t"] > SILENCIO:
                break
            await asyncio.sleep(1)
        if not respuestas:
            raise ProveedorNoDisponible("ComparaEnCasa no devolvió resultados")

        # Cada consulta repite planes ya recibidos: se queda la última versión de cada uno.
        planes: dict[tuple, Cobertura] = {}
        for r in respuestas:
            for c in comparaencasa_parser.parsear(r):
                planes[(c.aseguradora_id, c.nombre_plan, c.precio_mensual)] = c
        return list(planes.values())
