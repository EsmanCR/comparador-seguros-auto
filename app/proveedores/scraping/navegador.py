"""Base para adaptadores de scraping con Playwright, en modo asistido.

Modo asistido: la app abre una ventana de Chrome visible en la compu de la
persona, completa los datos sola y, cuando el sitio pide algo que solo puede
hacer una persona (un captcha) o un dato que falta en perfil.json, avisa en la
pantalla de la app y espera a que la persona lo haga en esa ventana.

Reglas para todos los adaptadores:
- Una sola cotización por búsqueda del usuario, nunca rastreos masivos.
- Los captchas los resuelve la persona. Nunca se usan servicios para saltearlos.
- Los datos de contacto salen solo de perfil.json, que la persona completa.
- Antes de activar un adaptador, revisar los términos de uso del sitio.
"""
from __future__ import annotations

import asyncio
import os
import re
from abc import abstractmethod
from contextlib import asynccontextmanager

from ...models import Cobertura, DatosCotizacion
from ...perfil import Perfil, cargar_perfil
from ..base import Proveedor, ProveedorNoDisponible

SELECTORES_CAPTCHA = (
    "iframe[src*='recaptcha'][src*='anchor']",  # casilla "No soy un robot"
    "iframe[src*='recaptcha'][src*='bframe']",  # desafío de imágenes
    "iframe[src*='hcaptcha']",
    "iframe[src*='turnstile']",
    "iframe[src*='challenges.cloudflare.com']",  # Cloudflare Turnstile
    "div.cf-turnstile",
)

#: segundos que se espera a que la persona resuelva un captcha o complete un dato
ESPERA_PERSONA = 300


def parsear_pesos(texto: str) -> float:
    """'$ 85.432,50' -> 85432.5"""
    limpio = re.sub(r"[^\d,]", "", texto).replace(",", ".")
    if not limpio:
        raise ValueError(f"No hay un monto en {texto!r}")
    return float(limpio)


class ProveedorScraping(Proveedor):
    url_cotizador: str
    timeout = 60.0 + ESPERA_PERSONA

    def __init__(self, perfil: Perfil | None = None) -> None:
        super().__init__()
        self.perfil = perfil or cargar_perfil()
        # COMPARADOR_HEADLESS=1 solo para pruebas automáticas; en uso real la
        # ventana tiene que verse para poder resolver captchas.
        self.headless = os.environ.get("COMPARADOR_HEADLESS") == "1"

    @asynccontextmanager
    async def pagina(self):
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            # channel="chrome" usa el Chrome instalado; si no está, Chromium de Playwright.
            try:
                browser = await p.chromium.launch(headless=self.headless, channel="chrome")
            except Exception:
                browser = await p.chromium.launch(headless=self.headless)
            context = await browser.new_context(locale="es-AR", viewport={"width": 1280, "height": 900})
            page = await context.new_page()
            page.set_default_timeout(30_000)
            try:
                yield page
            finally:
                self.avisar(None)
                await browser.close()

    async def cotizar(self, datos: DatosCotizacion) -> list[Cobertura]:
        async with self.pagina() as page:
            await page.goto(self.url_cotizador)
            return await self.completar_y_leer(page, datos)

    # --- ayudas para los adaptadores -------------------------------------

    async def hay_captcha(self, page) -> bool:
        for sel in SELECTORES_CAPTCHA:
            loc = page.locator(sel)
            if await loc.count() and await loc.first.is_visible():
                return True
        return False

    async def esperar_persona(self, page, mensaje: str, listo) -> None:
        """Avisa en la app y espera hasta que `listo()` devuelva True."""
        self.avisar(mensaje)
        try:
            await page.bring_to_front()
            for _ in range(ESPERA_PERSONA * 2):
                if await listo():
                    return
                await asyncio.sleep(0.5)
            raise ProveedorNoDisponible("No se completó el paso pedido a tiempo")
        finally:
            self.avisar(None)

    async def resolver_captcha_si_hay(self, page, despues_aparece: str | None = None) -> None:
        """Si hay captcha, pide a la persona que lo resuelva.

        Si se pasa `despues_aparece` (un selector), se espera a que ese elemento
        aparezca; si no, a que el captcha desaparezca o quede resuelto.
        """
        if not await self.hay_captcha(page):
            return

        async def listo() -> bool:
            if despues_aparece:
                return await page.locator(despues_aparece).count() > 0
            resuelto = await page.evaluate(
                "() => { const t = document.querySelector('textarea[name=\"g-recaptcha-response\"]');"
                " return !!(t && t.value); }"
            )
            return resuelto or not await self.hay_captcha(page)

        await self.esperar_persona(page, f"Resolvé el captcha en la ventana de {self.nombre}", listo)

    async def completar_o_pedir(self, page, selector: str, valor: str | None, que: str) -> None:
        """Completa un campo con un dato del perfil, o pide a la persona que lo cargue."""
        campo = page.locator(selector).first
        if valor:
            await campo.fill(valor)
            return

        async def listo() -> bool:
            return bool(await campo.input_value())

        await self.esperar_persona(
            page, f"Completá {que} en la ventana de {self.nombre} (o agregalo a perfil.json)", listo
        )

    @abstractmethod
    async def completar_y_leer(self, page, datos: DatosCotizacion) -> list[Cobertura]:
        """Completa el formulario del sitio y lee los planes."""
