"""Recorre el adaptador de ComparaEnCasa contra un sitio falso local (sin internet)."""
import asyncio
import json
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.models import DatosCotizacion
from app.perfil import Perfil
from app.proveedores.scraping import comparaencasa
from app.proveedores.scraping.comparaencasa import ComparaEnCasa

RESPUESTA = (Path(__file__).parent / "datos" / "comparaencasa_respuesta.json").read_bytes()

FORM = """<html><body>
<select name=car_brand><option value=""></option><option value=157>Volkswagen</option></select>
<select name=year><option value=""></option><option value=2018>2018</option></select>
<select name=car_model><option value=""></option></select>
<select name=car_version><option value=""></option></select>
<input type=radio name=is_zero_km value=1><input type=radio name=is_zero_km value=0>
<input type=radio name=has_gnc value=1 checked><input type=radio name=has_gnc value=0>
<input type=radio name=car_use value=u><input type=radio name=car_use value=p checked>
<input name=zip_code><input name=age><input type=radio name=gender value=M><input type=radio name=gender value=F>
<input name=email><input type=radio name=allow_promotion_email value=1 checked><input type=radio name=allow_promotion_email value=0>
<button id=comparar>Comparar</button>
<script>
const sel = (n) => document.querySelector(`select[name=${n}]`);
sel('car_brand').addEventListener('change', () => {});
sel('year').addEventListener('change', () => setTimeout(() => {
  sel('car_model').innerHTML = '<option value=""></option><option value=GOL>GOL</option><option value=GOLF>GOLF</option>';
}, 100));
sel('car_model').addEventListener('change', () => setTimeout(() => {
  sel('car_version').innerHTML = '<option value=""></option><option value=22557>1.6 3 P TREND L/17 TRENDLIN</option>';
}, 100));
document.getElementById('comparar').onclick = () => {
  const q = new URLSearchParams({gnc: document.querySelector('input[name=has_gnc]:checked').value,
    gender: document.querySelector('input[name=gender]:checked').value,
    email: document.querySelector('input[name=email]').value, v: sel('car_version').value});
  location.href = '/seguros-de-auto/resultados/vw/abc/?' + q;
};
</script></body></html>"""

RESULTADOS = """<html><body>Resultados
<script>setTimeout(() => fetch('/seguros-de-auto/resultados/obtener/null/abc/?mode=task'), 300);</script>
</body></html>"""


class _Sitio(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        _Sitio.pedidos.append(self.path)
        if "/obtener/" in self.path:
            cuerpo, tipo = RESPUESTA, "application/json"
        elif "/resultados/" in self.path:
            cuerpo, tipo = RESULTADOS.encode(), "text/html"
        else:
            cuerpo, tipo = FORM.encode(), "text/html"
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.end_headers()
        self.wfile.write(cuerpo)


@pytest.fixture
def sitio(monkeypatch):
    monkeypatch.setenv("COMPARADOR_HEADLESS", "1")
    monkeypatch.setattr(comparaencasa, "SILENCIO", 1)
    _Sitio.pedidos = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Sitio)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/seguros-de-auto/cotizador/"
    srv.shutdown()


def test_flujo_completo(sitio):
    p = ComparaEnCasa(perfil=Perfil(email="vos@ejemplo.com"))
    p.url_cotizador = sitio
    avisos = []
    p.avisar = avisos.append
    datos = DatosCotizacion(marca="Volkswagen", modelo="Gol", version="trend l/17 trendlin", anio=2018,
                            codigo_postal="1425", fecha_nacimiento=date(1990, 5, 1), sexo="F")
    coberturas = asyncio.run(p.cotizar(datos))
    assert len(coberturas) == 4
    enviado = next(x for x in _Sitio.pedidos if "/resultados/vw/" in x)
    assert "gnc=0" in enviado and "gender=F" in enviado and "v=22557" in enviado
    assert "vos%40ejemplo.com" in enviado
    assert not any(avisos)  # no hizo falta pedir nada a la persona
