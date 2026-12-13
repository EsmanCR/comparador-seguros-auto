"""Adaptador de La Caja (no está en ComparaEnCasa).

Relevado el 13/12/2026 en https://cotizador.lacaja.com.ar/seguro-auto (app Angular).

Paso 1 (/seguro-auto): año (#CAU-001-005), marca con sugerencias (#CAU-001-010),
modelo (#CAU-001-012) y versión (#CAU-001-014) como desplegables propios
(.dropdown__item), GNC (.radio-group__option SI/NO), casilla "Mi auto es de uso
particular" (#CAU-001-019), reCAPTCHA "No soy un robot" y SIGUIENTE (#CAU-001-007).
Paso 2 (/seguro-auto/contacto): código postal (#CAU-001-021), localidad
(#CAU-001-024), email (#CAU-001-026), celular obligatorio: área (#CAU-001-028) y
número (#CAU-001-030). COTIZAR (#CAU-001-035).
Paso 3 (/seguro-auto/cotizacion): una tarjeta (.card__container) por plan, con
precio con descuento y precio de lista; Todo Riesgo permite elegir franquicia
10 / 5 / 2 / 1 % de la suma asegurada, y cada una cambia el precio.
"""
from __future__ import annotations

import re
import unicodedata

from ...models import Cobertura, DatosCotizacion, Extra, TipoCobertura, Uso
from ..base import ProveedorNoDisponible
from .navegador import ProveedorScraping, parsear_pesos

URL = "https://cotizador.lacaja.com.ar/seguro-auto"

LEER_TARJETAS_JS = """
async () => {
  const leer = (c) => ({
    titulo: (c.querySelector('.card__header--title') || {}).innerText || '',
    precio: (c.querySelector('.card__header__price-value-discount') || {}).innerText || '',
    lista: (c.querySelector('.card__header__price-value-old') || {}).innerText || '',
    coberturas: [...c.querySelectorAll('.card__coverage-text')].map(s => ({
      nombre: s.innerText.trim(),
      incluida: /check/.test((s.querySelector('img') || {}).alt || ''),
    })),
  });
  const planes = [];
  for (const c of document.querySelectorAll('.card__container')) {
    const opciones = [...c.querySelectorAll('.radio-group__option-label')]
      .filter(o => /^\\d+%$/.test(o.innerText.trim()));
    if (!opciones.length) { planes.push({...leer(c), franquicia_pct: null}); continue; }
    for (const o of opciones) {
      o.click();
      await new Promise(r => setTimeout(r, 2500));
      planes.push({...leer(c), franquicia_pct: parseFloat(o.innerText)});
    }
  }
  const m = document.body.innerText.match(/SUMA ASEGURADA\\s*\\$\\s*([\\d.]+)/);
  return {suma: m ? m[1] : null, planes};
}
"""


def _norm(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()


def normalizar(datos: dict) -> list[Cobertura]:
    """Convierte lo leído de las tarjetas al esquema común."""
    suma = parsear_pesos(datos["suma"]) if datos.get("suma") else None
    vistos, res = set(), []
    for p in datos.get("planes", []):
        titulo = p.get("titulo", "").strip()
        if not titulo or not p.get("precio"):
            continue
        clave = (titulo, p["precio"], p.get("franquicia_pct"))
        if clave in vistos:  # la página repite tarjetas (versión móvil)
            continue
        vistos.add(clave)

        incluidas = {_norm(c["nombre"]) for c in p.get("coberturas", []) if c.get("incluida")}
        tiene = lambda palabra: any(palabra in n for n in incluidas)  # noqa: E731
        t = _norm(titulo)
        if "todo riesgo" in t:
            tipo = TipoCobertura.todo_riesgo_franquicia
        elif tiene("granizo") and (tiene("luneta") or tiene("vidrios")):
            tipo = TipoCobertura.terceros_completo_plus
        else:
            tipo = TipoCobertura.terceros_completo

        extras = set()
        if tiene("sustituto"):
            extras.add(Extra.auto_sustituto)
        if tiene("ruedas") or tiene("cerradura"):
            extras.add(Extra.ruedas_cerraduras)
        if tiene("granizo"):
            extras.add(Extra.granizo)
        if tiene("luneta") or tiene("vidrios"):
            extras.add(Extra.cristales)

        pct = p.get("franquicia_pct")
        precio = parsear_pesos(p["precio"])
        condiciones = []
        if p.get("lista"):
            condiciones.append(
                f"Precio promocional por 3 meses con débito automático; después $ {p['lista'].replace('$', '').strip()}"
            )
        if pct:
            condiciones.append(f"Franquicia del {pct:g} % de la suma asegurada")
        res.append(Cobertura(
            aseguradora_id="la_caja",
            aseguradora_nombre="La Caja",
            nombre_plan=f"{titulo} {pct:g} %" if pct else titulo,
            tipo=tipo,
            precio_mensual=precio,
            suma_asegurada=suma,
            franquicia=round(suma * pct / 100) if (pct and suma) else None,
            extras=sorted(extras, key=lambda e: e.value),
            condiciones=condiciones,
            url_contratar=URL,
        ))
    return res


class LaCaja(ProveedorScraping):
    aseguradora_id = "la_caja"
    nombre = "La Caja"
    url_cotizador = URL

    async def _desplegable(self, page, campo: str, texto: str, que: str) -> None:
        await page.locator(campo).click()
        items = page.locator(".dropdown__item")
        await items.first.wait_for()
        buscado = _norm(texto)
        textos = [_norm(t) for t in await items.all_inner_texts()]
        idx = next((i for i, t in enumerate(textos) if t.strip() == buscado), None)
        if idx is None:
            idx = next((i for i, t in enumerate(textos) if buscado and buscado in t), None)
        if idx is not None:
            await items.nth(idx).click()
            return

        async def elegido() -> bool:
            return bool(await page.locator(campo).input_value())

        await self.esperar_persona(page, f"Elegí {que} en la ventana de La Caja", elegido)

    async def completar_y_leer(self, page, datos: DatosCotizacion) -> list[Cobertura]:
        if datos.uso != Uso.particular:
            raise ProveedorNoDisponible("La Caja cotiza online solo autos de uso particular")

        await page.locator("#CAU-001-005").fill(str(datos.anio))
        await page.locator("#CAU-001-010").fill(datos.marca)
        sugerencia = page.locator(f"text=/^\\s*{re.escape(datos.marca)}\\s*$/i").last
        await sugerencia.wait_for()
        await sugerencia.click()
        await self._desplegable(page, "#CAU-001-012", datos.modelo, "el modelo")
        await self._desplegable(page, "#CAU-001-014", datos.version or "\0", "la versión exacta")
        await page.locator(".radio-group__option", has_text="SI" if datos.gnc else "NO").first.click()
        if not await page.locator("#CAU-001-019").is_checked():
            await page.get_by_text("Mi auto es de uso particular").first.click()

        await self.resolver_captcha_si_hay(page)
        await page.locator("#CAU-001-007").click()
        await page.wait_for_url("**/contacto", timeout=30_000)

        await page.locator("#CAU-001-021").fill(datos.codigo_postal)
        await page.locator("#CAU-001-024").click()
        localidades = page.locator(".dropdown__item")
        await localidades.first.wait_for()
        if await localidades.count() == 1:
            await localidades.first.click()
        else:
            async def localidad() -> bool:
                return bool(await page.locator("#CAU-001-024").input_value())

            await self.esperar_persona(page, "Elegí tu localidad en la ventana de La Caja", localidad)

        await self.completar_o_pedir(page, "#CAU-001-026", self.perfil.email, "tu email")
        await self.completar_o_pedir(page, "#CAU-001-028", self.perfil.telefono_area, "el código de área del celular")
        await self.completar_o_pedir(page, "#CAU-001-030", self.perfil.telefono_numero, "el número de celular")
        await page.locator("#CAU-001-035").click()
        await page.wait_for_url("**/cotizacion", timeout=60_000)
        await page.locator(".card__container").first.wait_for()

        leido = await page.evaluate(LEER_TARJETAS_JS)
        coberturas = normalizar(leido)
        if not coberturas:
            raise ProveedorNoDisponible("La Caja no mostró planes")
        return coberturas
