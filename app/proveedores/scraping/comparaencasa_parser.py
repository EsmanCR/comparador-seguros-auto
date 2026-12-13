"""Convierte la respuesta JSON de ComparaEnCasa al esquema común.

La página de resultados consulta, por cada aseguradora, la URL
/seguros-de-auto/resultados/obtener/null/<id>/?mode=task&task_id_set=[...]
y recibe {"data": {"elements": [...], "done_task_list": [...]}}.
Cada elemento es un plan. Campos usados (relevados el 13/12/2026):
company_id, company_name, policy_family_code, policy_name, monthly_price,
monthly_price_inflated, discount, installments, car_value, benefits
(lista de {code, name, value, valueBol}) y rating_info.
"""
from __future__ import annotations

import re
import unicodedata

from ...models import Cobertura, Extra, TipoCobertura

# Códigos de beneficio de ComparaEnCasa
RC, ROBO_TOTAL, FRANQUICIA, LUNETA, VIDRIOS, CERRADURA, REPOSICION_0KM, RUEDA, GRANIZO, REMOLQUE = (
    1, 2, 7, 10, 11, 13, 15, 17, 18, 22,
)

# company_id de ComparaEnCasa -> id en app/data/aseguradoras.json
IDS = {
    "sancristobal": "san_cristobal",
    "lasegunda": "la_segunda",
    "mercantilandina": "mercantil_andina",
}


def _norm(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return texto.lower()


def _beneficios(el: dict) -> dict[int, dict]:
    return {b["code"]: b for b in el.get("benefits") or [] if isinstance(b, dict)}


def _incluye(bs: dict[int, dict], codigo: int) -> bool:
    b = bs.get(codigo)
    return bool(b and b.get("valueBol"))


def tipo_cobertura(el: dict, bs: dict[int, dict]) -> TipoCobertura | None:
    familia = (el.get("policy_family_code") or "").lower()
    nombre = _norm(el.get("policy_name") or "")
    if familia == "rc":
        return TipoCobertura.rc
    if familia == "tb":
        return TipoCobertura.terceros_basico
    if familia in ("tcb", "tcp"):
        granizo_y_cristales = _incluye(bs, GRANIZO) and (_incluye(bs, LUNETA) or _incluye(bs, VIDRIOS))
        return TipoCobertura.terceros_completo_plus if granizo_y_cristales else TipoCobertura.terceros_completo
    if familia.startswith("tr"):
        if "sin franquicia" in nombre or familia == "trsf":
            return TipoCobertura.todo_riesgo_sin_franquicia
        return TipoCobertura.todo_riesgo_franquicia
    return None  # ej. "gar" (garage): no es una cobertura comparable


def franquicia(texto: str | None, valor_auto: float | None) -> float | None:
    if not texto:
        return None
    t = _norm(texto)
    pct = re.search(r"(\d+(?:[.,]\d+)?)\s*%", t)
    if pct and valor_auto:
        return round(float(pct.group(1).replace(",", ".")) * valor_auto / 100)
    monto = re.search(r"\$\s*([\d.]+(?:,\d+)?)", t)
    if monto:
        return float(monto.group(1).replace(".", "").replace(",", "."))
    return None


def _km(texto: str) -> int:
    m = re.search(r"(\d[\d.]*)\s*km", _norm(texto))
    return int(m.group(1).replace(".", "")) if m else 0


def extras(bs: dict[int, dict]) -> list[Extra]:
    res: set[Extra] = set()
    if _incluye(bs, REMOLQUE) and _km(bs[REMOLQUE].get("value") or "") >= 300:
        res.add(Extra.grua_300km)
    if _incluye(bs, REPOSICION_0KM):
        res.add(Extra.reposicion_0km)
    if _incluye(bs, CERRADURA) or _incluye(bs, RUEDA):
        res.add(Extra.ruedas_cerraduras)
    if _incluye(bs, GRANIZO):
        res.add(Extra.granizo)
    if _incluye(bs, LUNETA) or _incluye(bs, VIDRIOS):
        res.add(Extra.cristales)
    for b in bs.values():
        if not b.get("valueBol"):
            continue
        n = _norm(f"{b.get('name', '')} {b.get('value', '')}")
        if "mercosur" in n or "limitrofe" in n or "chile" in n:
            res.add(Extra.paises_limitrofes)
        if "sustituto" in n or "auto de reemplazo" in n:
            res.add(Extra.auto_sustituto)
        if "legal" in n or "viajero" in n:
            res.add(Extra.asistencia_legal_viajero)
    return sorted(res, key=lambda e: e.value)


def criterios_reputacion(rating: dict | None) -> dict[str, float]:
    """Pasa los indicadores de ComparaEnCasa a nuestra escala de 0 a 100."""
    if not rating:
        return {}
    crit: dict[str, float] = {}
    if isinstance(rating.get("financial_rating"), (int, float)):
        crit["solidez_financiera"] = float(rating["financial_rating"]) * 10
    canales = [rating.get(k) for k in ("has_online_verification", "has_online_policy",
                                       "has_phone_callcenter", "has_personal_account", "has_mobile_app")]
    canales = [c for c in canales if isinstance(c, bool)]
    if canales:
        crit["canales_servicio"] = round(100 * sum(canales) / len(canales))
    return crit


def id_aseguradora(company_id: str) -> str:
    return IDS.get(company_id, company_id)


def parsear(respuesta: dict) -> list[Cobertura]:
    coberturas = []
    for el in (respuesta.get("data") or {}).get("elements") or []:
        bs = _beneficios(el)
        tipo = tipo_cobertura(el, bs)
        precio = el.get("monthly_price")
        if tipo is None or not precio:
            continue
        valor_auto = el.get("car_value")
        texto_franq = (bs.get(FRANQUICIA) or {}).get("value") if tipo == TipoCobertura.todo_riesgo_franquicia else None
        condiciones = []
        if bs.get(RC, {}).get("value"):
            condiciones.append(f"RC: {bs[RC]['value']}")
        if texto_franq:
            condiciones.append(texto_franq)
        if el.get("discount") and el.get("monthly_price_inflated"):
            condiciones.append(
                f"Incluye {el['discount']} % de descuento online (precio de lista $ {round(el['monthly_price_inflated']):,})".replace(",", ".")
            )
        if _incluye(bs, REMOLQUE):
            condiciones.append(f"Remolque: {bs[REMOLQUE]['value']}")
        coberturas.append(Cobertura(
            aseguradora_id=id_aseguradora(el.get("company_id") or ""),
            aseguradora_nombre=el.get("company_name"),
            nombre_plan=el.get("policy_name") or "",
            tipo=tipo,
            precio_mensual=float(precio),
            suma_asegurada=float(valor_auto) if valor_auto else None,
            franquicia=franquicia(texto_franq, valor_auto),
            extras=extras(bs),
            condiciones=condiciones,
            url_contratar="https://www.comparaencasa.com/seguros-de-auto/cotizador/",
            criterios_reputacion=criterios_reputacion(el.get("rating_info")),
            fuente_reputacion="ComparaEnCasa",
        ))
    return coberturas
