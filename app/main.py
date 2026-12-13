"""API y servidor web del comparador."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .cuestionario import PREGUNTAS, Respuestas, Sugerencia, sugerir
from .escalas import beneficios, reputacion
from .models import NOMBRES_COBERTURA, DatosCotizacion
from .proveedores.registro import BUSQUEDAS, iniciar_busqueda, proveedores_activos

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


def _armar_filas(resultados):
    aseguradoras = reputacion.cargar_aseguradoras()
    filas, fallas = [], []
    for r in resultados:
        a = aseguradoras.get(r.aseguradora_id)
        nombre = a.nombre if a else r.aseguradora_id
        if not r.ok:
            fallas.append({"aseguradora": nombre, "error": r.error})
            continue
        for c in r.coberturas:
            # Un multicotizador devuelve planes de muchas aseguradoras: la
            # reputación se busca por la aseguradora de cada plan.
            a_plan = aseguradoras.get(c.aseguradora_id) or reputacion.Aseguradora(
                id=c.aseguradora_id, nombre=c.aseguradora_nombre or c.aseguradora_id, sitio="")
            nombre_plan = a_plan.nombre
            rep = reputacion.calcular(a_plan, c.criterios_reputacion)
            if rep.excluida:
                fallas.append({"aseguradora": nombre_plan, "error": f"Excluida: {rep.estado_regulatorio}"})
                continue
            filas.append({
                "aseguradora": nombre_plan,
                "fuente": nombre,
                "reputacion": rep.model_dump(),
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
                "url_contratar": c.url_contratar or a_plan.sitio or None,
            })
    filas.sort(key=lambda f: f["precio_mensual"])
    return filas, fallas


@app.post("/api/cotizar")
async def cotizar(datos: DatosCotizacion):
    b = iniciar_busqueda(datos)
    return {"id": b.id}


@app.get("/api/cotizar/{busqueda_id}")
def estado_busqueda(busqueda_id: str):
    b = BUSQUEDAS.get(busqueda_id)
    if not b:
        raise HTTPException(404, "Búsqueda inexistente")
    terminados = [e.resultado for e in b.proveedores.values() if e.resultado]
    filas, fallas = _armar_filas(terminados)
    return {
        "terminada": b.terminada,
        "proveedores": [
            {"nombre": e.nombre, "estado": e.estado, "aviso": e.aviso} for e in b.proveedores.values()
        ],
        "resultados": filas,
        "fallas": fallas,
    }
