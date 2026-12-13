from app.models import Extra, TipoCobertura
from app.proveedores.scraping.lacaja import normalizar

C = lambda nombre, ok=True: {"nombre": nombre, "incluida": ok}  # noqa: E731
BASE = [C("Asistencia mecánica y remolque"), C("Ruedas"), C("Vidrios laterales"), C("Responsabilidad Civil")]

LEIDO = {
    "suma": "16.317.500",
    "planes": [
        {"titulo": "Terceros Completo", "precio": "117.203", "lista": "$ 146.504", "franquicia_pct": None,
         "coberturas": BASE + [C("Daños por granizo", False), C("Auto sustituto ante pérdidas totales", False)]},
        {"titulo": "Terceros Completo con Granizo", "precio": "144.485", "lista": "$ 180.606", "franquicia_pct": None,
         "coberturas": BASE + [C("Luneta y parabrisas"), C("Daños por granizo"), C("Auto sustituto ante pérdidas totales")]},
        {"titulo": "Todo Riesgo con franquicia", "precio": "169.275", "lista": "$ 211.594", "franquicia_pct": 10,
         "coberturas": BASE + [C("Daños por granizo")]},
        {"titulo": "Todo Riesgo con franquicia", "precio": "212.918", "lista": "$ 266.148", "franquicia_pct": 1,
         "coberturas": BASE + [C("Daños por granizo")]},
        # tarjeta repetida (versión móvil)
        {"titulo": "Terceros Completo", "precio": "117.203", "lista": "$ 146.504", "franquicia_pct": None, "coberturas": BASE},
    ],
}


def test_normaliza_planes_de_la_caja():
    cs = normalizar(LEIDO)
    assert [(c.tipo, c.precio_mensual) for c in cs] == [
        (TipoCobertura.terceros_completo, 117203),
        (TipoCobertura.terceros_completo_plus, 144485),
        (TipoCobertura.todo_riesgo_franquicia, 169275),
        (TipoCobertura.todo_riesgo_franquicia, 212918),
    ]
    tc, plus, tr10, tr1 = cs
    assert Extra.granizo not in tc.extras and Extra.auto_sustituto in plus.extras
    assert tr10.franquicia == 1631750 and tr1.franquicia == 163175
    assert tr1.nombre_plan == "Todo Riesgo con franquicia 1 %"
    assert "después $ 146.504" in tc.condiciones[0]
