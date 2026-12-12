"""API y servidor web del comparador."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .cuestionario import PREGUNTAS, Respuestas, Sugerencia, sugerir
from .escalas import beneficios, reputacion
from .models import NOMBRES_COBERTURA, DatosCotizacion
from .proveedores.registro import cotizar_todos, proveedores_activos

ESTATICOS = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Comparador de seguros de auto")
app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")


@app.get("/")
def inicio():
    return FileResponse(ESTATICOS / "index.html")


@app.get("/api/preguntas")
def preguntas():
    return {"preguntas": PREGUNTAS}


@app.post("/api/sugerencia", response_model=Sugerencia)
def sugerencia(r: Respuestas):
    return sugerir(r)


@app.get("/api/estado")
def estado():
    return {
        "demo": os.environ.get("COMPARADOR_DEMO") == "1",
        "proveedores": [p.aseguradora_id for p in proveedores_activos()],
    }


@app.post("/api/cotizar")
async def cotizar(datos: DatosCotizacion):
    aseguradoras = reputacion.cargar_aseguradoras()
    resultados = await cotizar_todos(datos)

    filas, fallas = [], []
    for r in resultados:
        a = aseguradoras.get(r.aseguradora_id)
        nombre = a.nombre if a else r.aseguradora_id
        if not r.ok:
            fallas.append({"aseguradora": nombre, "error": r.error})
            continue
        rep = reputacion.calcular(a) if a else None
        if rep and rep.excluida:
            fallas.append({"aseguradora": nombre, "error": f"Excluida: {rep.estado_regulatorio}"})
            continue
        for c in r.coberturas:
            filas.append({
                "aseguradora": nombre,
                "reputacion": rep.model_dump() if rep else None,
                "plan": c.nombre_plan,
                "tipo": c.tipo.value,
                "tipo_nombre": NOMBRES_COBERTURA[c.tipo],
                "precio_mensual": c.precio_mensual,
                "suma_asegurada": c.suma_asegurada,
                "franquicia": c.franquicia,
                "franquicia_pct": beneficios.porcentaje_franquicia(c),
                "extras": [e.value for e in c.extras],
                "condiciones": c.condiciones,
                "puntaje_beneficios": beneficios.puntaje_beneficios(c),
                "url_contratar": c.url_contratar or (a.sitio if a else None),
            })
    filas.sort(key=lambda f: f["precio_mensual"])
    return {"resultados": filas, "fallas": fallas}
