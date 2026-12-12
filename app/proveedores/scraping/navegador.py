"""Base para adaptadores de scraping con Playwright.

Reglas para todos los adaptadores:
- Una sola cotización por búsqueda del usuario, nunca rastreos masivos.
- Si aparece un captcha, se abandona (ProveedorNoDisponible). No se evade.
- No se cargan datos de contacto reales del usuario (email, teléfono, DNI).
  Si el sitio los exige antes de mostrar el precio, el adaptador se descarta.
- Antes de activar un adaptador, revisar los términos de uso del sitio.
"""
from __future__ import annotations

import re
from abc import abstractmethod
from contextlib import asynccontextmanager

from ...models import Cobertura, DatosCotizacion
from ..base import Proveedor, ProveedorNoDisponible

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def parsear_pesos(texto: str) -> float:
    """'$ 85.432,50' -> 85432.5"""
    limpio = re.sub(r"[^\d,]", "", texto).replace(",", ".")
    if not limpio:
        raise ValueError(f"No hay un monto en {texto!r}")
    return float(limpio)


class ProveedorScraping(Proveedor):
    url_cotizador: str
    headless: bool = True

    @asynccontextmanager
    async def pagina(self):
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            context = await browser.new_context(user_agent=USER_AGENT, locale="es-AR")
            page = await context.new_page()
            page.set_default_timeout(self.timeout * 1000 / 2)
            try:
                yield page
            finally:
                await browser.close()

    async def cotizar(self, datos: DatosCotizacion) -> list[Cobertura]:
        async with self.pagina() as page:
            await page.goto(self.url_cotizador)
            if await page.locator("iframe[src*='recaptcha'], iframe[src*='hcaptcha']").count():
                raise ProveedorNoDisponible("El sitio pide captcha")
            return await self.completar_y_leer(page, datos)

    @abstractmethod
    async def completar_y_leer(self, page, datos: DatosCotizacion) -> list[Cobertura]:
        """Completa el formulario del sitio y lee los planes."""
