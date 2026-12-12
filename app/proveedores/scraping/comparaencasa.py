"""Adaptador de ComparaEnCasa (multicotizador, más de 30 compañías).

Relevado el 12/12/2026 en https://www.comparaencasa.com/seguros-de-auto/cotizador/
Paso 1: marca, año, modelo, versión (desplegables con buscador estilo select2),
GNC (radio has_gnc), uso en aplicaciones (radio car_use), código postal (zip_code).
Paso 2 (se despliega en la misma página): edad (age), género (radio gender),
email (email) y si acepta promociones (radio allow_promotion_email).
No se vio captcha. Al tocar "Comparar" se aceptan sus términos y condiciones.

EN CONSTRUCCIÓN: falta relevar la página de resultados para leer los planes,
y verificar los valores de los radios (has_gnc, car_use, gender) en el sitio real.
Por eso no está registrado en proveedores_activos().
"""
from __future__ import annotations

from ...models import Cobertura, DatosCotizacion, Uso
from ...perfil import edad
from ..base import ProveedorNoDisponible
from .navegador import ProveedorScraping


class ComparaEnCasa(ProveedorScraping):
    aseguradora_id = "comparaencasa"
    nombre = "ComparaEnCasa"
    url_cotizador = "https://www.comparaencasa.com/seguros-de-auto/cotizador/"

    async def _elegir(self, page, etiqueta: str, texto: str) -> None:
        """Abre el desplegable que sigue a `etiqueta`, escribe y elige la primera opción."""
        await page.locator(f"label:has-text('{etiqueta}') + * .select2-selection, "
                           f"label:has-text('{etiqueta}') ~ * .select2-selection").first.click()
        await page.keyboard.type(texto)
        await page.locator(".select2-results__option--highlighted").first.wait_for()
        await page.keyboard.press("Enter")

    async def completar_y_leer(self, page, datos: DatosCotizacion) -> list[Cobertura]:
        if datos.uso == Uso.comercial:
            raise ProveedorNoDisponible("ComparaEnCasa no cotiza uso comercial online")

        await self._elegir(page, "Marca", datos.marca)
        await self._elegir(page, "Año", str(datos.anio))
        await self._elegir(page, "Modelo", datos.modelo.split()[0])
        if datos.version:
            await self._elegir(page, "Versión", datos.version)
        else:
            async def version_elegida() -> bool:
                txt = await page.locator("label:has-text('Versión') ~ * .select2-selection__rendered").first.inner_text()
                return "Seleccion" not in txt
            await self.esperar_persona(page, "Elegí la versión exacta en la ventana de ComparaEnCasa", version_elegida)

        await page.check(f"input[name=has_gnc][value='{1 if datos.gnc else 0}']")
        await page.check(f"input[name=car_use][value='{1 if datos.uso == Uso.aplicaciones else 0}']")
        await page.fill("input[name=zip_code]", datos.codigo_postal)

        await page.fill("input[name=age]", str(edad(datos.fecha_nacimiento)))
        if datos.sexo:
            await page.check(f"input[name=gender][value='{datos.sexo}']")
        await self.completar_o_pedir(page, "input[name=email]", self.perfil.email, "tu email")

        await self.resolver_captcha_si_hay(page)
        raise ProveedorNoDisponible("Lectura de resultados de ComparaEnCasa todavía no implementada")
