import json
from pathlib import Path

from app.models import Extra, TipoCobertura
from app.proveedores.scraping.comparaencasa_parser import franquicia, parsear

RESPUESTA = json.loads((Path(__file__).parent / "datos" / "comparaencasa_respuesta.json").read_text(encoding="utf-8"))


def test_parsea_planes_y_descarta_garage():
    planes = {(c.aseguradora_id, c.tipo) for c in parsear(RESPUESTA)}
    assert planes == {
        ("mapfre", TipoCobertura.terceros_completo_plus),
        ("allianz", TipoCobertura.todo_riesgo_franquicia),
        ("la_segunda", TipoCobertura.rc),
        ("galeno", TipoCobertura.todo_riesgo_franquicia),
    }


def test_extras_condiciones_y_reputacion():
    mapfre = next(c for c in parsear(RESPUESTA) if c.aseguradora_id == "mapfre")
    assert mapfre.precio_mensual == 127029.7
    assert set(mapfre.extras) == {Extra.granizo, Extra.cristales, Extra.grua_300km, Extra.paises_limitrofes}
    assert any("25 % de descuento" in t for t in mapfre.condiciones)
    assert mapfre.criterios_reputacion == {"solidez_financiera": 80.0, "canales_servicio": 80}


def test_franquicia_porcentaje_y_monto():
    allianz = next(c for c in parsear(RESPUESTA) if c.aseguradora_id == "allianz")
    assert allianz.franquicia == 823500  # 5 % de 16.470.000
    assert Extra.grua_300km not in allianz.extras  # solo 100 km
    galeno = next(c for c in parsear(RESPUESTA) if c.aseguradora_id == "galeno")
    assert galeno.franquicia == 450000
    assert franquicia(None, 1000) is None
