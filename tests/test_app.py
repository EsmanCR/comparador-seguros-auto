import asyncio
from datetime import date

from fastapi.testclient import TestClient

from app.cuestionario import Respuestas, sugerir
from app.escalas import beneficios, reputacion
from app.main import app
from app.models import Cobertura, DatosCotizacion, Extra, TipoCobertura
from app.proveedores.base import Proveedor
from app.proveedores.registro import cotizar_todos
from app.proveedores.scraping.navegador import parsear_pesos

DATOS = DatosCotizacion(marca="Volkswagen", modelo="Gol Trend", anio=2018,
                        codigo_postal="1425", fecha_nacimiento=date(1990, 5, 1))


def test_sugerencia_auto_prendado_va_a_todo_riesgo():
    r = sugerir(Respuestas(valor_auto="bajo", prendado=True, podria_reponerlo=True,
                           zona_granizo=False, prioridad="equilibrio"))
    assert r.tipo == TipoCobertura.todo_riesgo_franquicia


def test_sugerencia_auto_viejo_prioriza_precio():
    r = sugerir(Respuestas(valor_auto="bajo", prendado=False, podria_reponerlo=True,
                           zona_granizo=False, prioridad="precio"))
    assert r.tipo == TipoCobertura.rc


def test_sugerencia_no_baja_de_terceros_completo_si_no_puede_reponer():
    r = sugerir(Respuestas(valor_auto="medio", prendado=False, podria_reponerlo=False,
                           zona_granizo=False, prioridad="precio"))
    assert r.tipo == TipoCobertura.terceros_completo


def test_granizo_sube_a_terceros_completo_plus():
    r = sugerir(Respuestas(valor_auto="medio", prendado=False, podria_reponerlo=True,
                           zona_granizo=True, prioridad="equilibrio"))
    assert r.tipo == TipoCobertura.terceros_completo_plus


def _cob(**kw):
    base = dict(aseguradora_id="x", nombre_plan="p", tipo=TipoCobertura.terceros_completo, precio_mensual=1)
    return Cobertura(**{**base, **kw})


def test_beneficios_extras_y_tope():
    assert beneficios.puntaje_beneficios(_cob(extras=[Extra.grua_300km, Extra.granizo])) == 49
    c = _cob(tipo=TipoCobertura.todo_riesgo_sin_franquicia, extras=list(Extra))
    assert beneficios.puntaje_beneficios(c) == 100


def test_beneficios_franquicia_baja_puntua_mas():
    baja = _cob(tipo=TipoCobertura.todo_riesgo_franquicia, suma_asegurada=10_000_000, franquicia=100_000)
    alta = _cob(tipo=TipoCobertura.todo_riesgo_franquicia, suma_asegurada=10_000_000, franquicia=800_000)
    assert beneficios.puntos_base(baja) == 75
    assert beneficios.puntos_base(alta) == 60


def test_reputacion_parcial_con_participacion():
    a = reputacion.cargar_aseguradoras()["federacion_patronal"]
    rep = reputacion.calcular(a)
    assert rep.parcial and rep.puntaje is not None and not rep.excluida


def test_reputacion_excluye_revocadas():
    a = reputacion.Aseguradora(id="z", nombre="Z", sitio="", estado_regulatorio="revocada")
    assert reputacion.calcular(a).excluida


def test_parsear_pesos():
    assert parsear_pesos("$ 85.432,50") == 85432.5


class _Lento(Proveedor):
    aseguradora_id = "lento"
    timeout = 0.05

    async def cotizar(self, datos):
        await asyncio.sleep(1)


class _Roto(Proveedor):
    aseguradora_id = "roto"

    async def cotizar(self, datos):
        raise RuntimeError("cambió el sitio")


class _Ok(Proveedor):
    aseguradora_id = "ok"

    async def cotizar(self, datos):
        return [_cob(aseguradora_id="ok")]


def test_un_proveedor_que_falla_no_frena_al_resto():
    res = asyncio.run(cotizar_todos(DATOS, [_Lento(), _Roto(), _Ok()]))
    por_id = {r.aseguradora_id: r for r in res}
    assert por_id["lento"].error == "Tardó demasiado"
    assert por_id["roto"].error == "cambió el sitio"
    assert por_id["ok"].ok and len(por_id["ok"].coberturas) == 1


def _esperar_busqueda(c, id_):
    import time
    for _ in range(50):
        r = c.get(f"/api/cotizar/{id_}").json()
        if r["terminada"]:
            return r
        time.sleep(0.1)
    raise AssertionError("la búsqueda no terminó")


def test_api_demo(monkeypatch):
    monkeypatch.setenv("COMPARADOR_DEMO", "1")
    with TestClient(app) as c:
        assert c.get("/").status_code == 200
        id_ = c.post("/api/cotizar", json=DATOS.model_dump(mode="json")).json()["id"]
        r = _esperar_busqueda(c, id_)
    assert len(r["resultados"]) == 9
    assert all(p["estado"] == "listo" for p in r["proveedores"])
    precios = [f["precio_mensual"] for f in r["resultados"]]
    assert precios == sorted(precios)
    assert all(f["plan"].startswith("[DEMO]") for f in r["resultados"])


def test_api_sin_proveedores(monkeypatch):
    monkeypatch.delenv("COMPARADOR_DEMO", raising=False)
    import app.proveedores.registro as registro
    monkeypatch.setattr(registro, "proveedores_activos", lambda: [])
    with TestClient(app) as c:
        id_ = c.post("/api/cotizar", json=DATOS.model_dump(mode="json")).json()["id"]
        r = _esperar_busqueda(c, id_)
    assert r["resultados"] == [] and r["proveedores"] == []


class _PideAlgo(Proveedor):
    """Simula un sitio que pide un captcha y espera a que la persona lo resuelva."""
    aseguradora_id = "pide"
    nombre = "Pide Algo"

    def __init__(self):
        super().__init__()
        self.resuelto = asyncio.Event()

    async def cotizar(self, datos):
        self.avisar("Resolvé el captcha en la ventana de Pide Algo")
        await self.resuelto.wait()
        self.avisar(None)
        return [_cob(aseguradora_id="pide")]


def test_busqueda_muestra_aviso_y_espera_a_la_persona():
    from app.proveedores.registro import iniciar_busqueda

    async def escenario():
        p = _PideAlgo()
        b = iniciar_busqueda(DATOS, [p])
        await asyncio.sleep(0.05)
        e = b.proveedores["pide"]
        assert e.estado == "esperando_vos" and "captcha" in e.aviso
        p.resuelto.set()
        await asyncio.sleep(0.05)
        assert b.terminada and e.estado == "listo" and e.aviso is None

    asyncio.run(escenario())


def test_edad_desde_perfil():
    from app.perfil import edad
    assert edad(date(1990, 12, 13), hoy=date(2026, 12, 12)) == 35
    assert edad(date(1990, 12, 12), hoy=date(2026, 12, 12)) == 36


def test_reputacion_completa_con_criterios_de_la_fuente():
    a = reputacion.Aseguradora(id="nueva", nombre="Nueva", sitio="")
    rep = reputacion.calcular(a, {"solidez_financiera": 90, "canales_servicio": 60})
    assert rep.puntaje == 82 and rep.parcial
