"""Prueba el modo asistido contra una página local (sin internet)."""
import asyncio

import pytest

from app.models import Cobertura, TipoCobertura
from app.perfil import Perfil
from app.proveedores.scraping.navegador import ProveedorScraping, parsear_pesos

PAGINA = """
<html><body>
  <input id="email">
  <iframe src="http://localhost:9/recaptcha/api2/anchor?k=x" width="300" height="80"></iframe>
  <textarea name="g-recaptcha-response" style="display:none"></textarea>
  <button id="ver" onclick="document.body.insertAdjacentHTML('beforeend',
    '<div class=plan><span class=n>Plan C</span><span class=p>$ 41.500,00</span></div>')">Ver</button>
</body></html>
"""


class _SitioFalso(ProveedorScraping):
    aseguradora_id = "falso"
    nombre = "Sitio Falso"

    async def completar_y_leer(self, page, datos):
        await page.set_content(PAGINA)
        await self.completar_o_pedir(page, "#email", self.perfil.email, "tu email")
        await self.resolver_captcha_si_hay(page)
        await page.click("#ver")
        precio = parsear_pesos(await page.locator(".plan .p").inner_text())
        return [Cobertura(aseguradora_id="falso", nombre_plan="Plan C",
                          tipo=TipoCobertura.terceros_completo, precio_mensual=precio)]


@pytest.fixture
def headless(monkeypatch):
    monkeypatch.setenv("COMPARADOR_HEADLESS", "1")


def test_modo_asistido_completa_perfil_y_espera_captcha(headless):
    p = _SitioFalso(perfil=Perfil(email="vos@ejemplo.com"))
    p.url_cotizador = "about:blank"
    avisos = []
    p.avisar = avisos.append

    async def persona_resuelve():
        # La "persona" resuelve el captcha cuando ve el aviso.
        while not any(avisos):
            await asyncio.sleep(0.1)
        await p._pagina.evaluate(
            "() => document.querySelector('textarea[name=\"g-recaptcha-response\"]').value = 'ok'")

    original = p.pagina

    def pagina_espiada():
        cm = original()

        class Envoltura:
            async def __aenter__(self_inner):
                p._pagina = await cm.__aenter__()
                return p._pagina

            async def __aexit__(self_inner, *a):
                return await cm.__aexit__(*a)

        return Envoltura()

    p.pagina = pagina_espiada

    async def escenario():
        return await asyncio.gather(p.cotizar(None), persona_resuelve())

    coberturas, _ = asyncio.run(escenario())
    assert coberturas[0].precio_mensual == 41500.0
    assert "Resolvé el captcha en la ventana de Sitio Falso" in avisos
    assert avisos[-1] is None  # el aviso se borra al terminar
