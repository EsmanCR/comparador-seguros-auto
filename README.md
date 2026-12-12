# Comparador de seguros de auto

App web para comparar seguros de auto en Argentina (zona inicial: AMBA). Hace unas preguntas para sugerir un tipo de cobertura, pide los datos del auto una sola vez, cotiza en paralelo en cada aseguradora y muestra una lista con precio, franquicia, beneficios, condiciones y reputación.

## Cómo correrla

```bash
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload
```

Abrí http://localhost:8000.

Para ver la pantalla con precios **inventados** (modo demostración):

```bash
COMPARADOR_DEMO=1 uvicorn app.main:app --reload      # en Windows PowerShell: $env:COMPARADOR_DEMO=1
```

Pruebas: `pytest`.

## Estado

| Parte | Estado |
| --- | --- |
| Preguntas iniciales y sugerencia de cobertura | Hecho (`app/cuestionario.py`) |
| Formulario único | Hecho |
| Escala de beneficios (0 a 100) | Hecho (`app/escalas/beneficios.py`) |
| Escala de reputación (0 a 100, 1 a 5 estrellas) | Hecha la lógica; faltan datos (`app/data/aseguradoras.json`) |
| Lista de resultados con orden por precio, reputación, beneficios o mejor valor | Hecho |
| Adaptadores de scraping | Pendiente: ninguna aseguradora conectada todavía |

## Estructura

```
app/
  main.py                  API (FastAPI) y servidor de la página
  models.py                esquema común: datos de entrada y coberturas
  cuestionario.py          preguntas iniciales y regla de sugerencia
  escalas/beneficios.py    puntaje de beneficios por póliza
  escalas/reputacion.py    puntaje de reputación por aseguradora
  data/aseguradoras.json   datos de reputación (a completar)
  proveedores/base.py      interfaz común Proveedor.cotizar(datos) -> [Cobertura]
  proveedores/registro.py  qué proveedores están activos y orquestador en paralelo
  proveedores/scraping/    base Playwright y un adaptador por aseguradora
  proveedores/demo.py      precios inventados para probar la pantalla
  static/                  página web (HTML, CSS, JS sin frameworks)
```

## Cómo sumar una aseguradora

1. Revisar los términos de uso del sitio. Si prohíben el uso automatizado, no se hace el adaptador.
2. Crear `app/proveedores/scraping/<id>.py` con una clase que herede de `ProveedorScraping`, defina `aseguradora_id` y `url_cotizador`, e implemente `completar_y_leer(page, datos)`: completar el formulario con `datos` y devolver una lista de `Cobertura`.
3. Mapear cada plan del sitio a un `TipoCobertura` y a la lista de `Extra`.
4. Registrarlo en `proveedores_activos()` de `app/proveedores/registro.py`.

Reglas: una cotización por búsqueda, sin rastreos masivos; si hay captcha se abandona; nunca se cargan email, teléfono o DNI reales del usuario.

## Antes de lanzarla al público

- **Intermediación:** la intermediación en seguros en Argentina está reservada a productores asesores matriculados ante la SSN (Ley 22.400). Para cobrar comisiones o emitir pólizas hace falta un PAS o un bróker asociado.
- **Términos de uso:** el scraping que sirve para uso personal puede no estar permitido para un servicio público. La arquitectura permite reemplazar cada adaptador de scraping por la API de un bróker con convenio sin tocar el resto.
- **Datos personales (Ley 25.326):** pedir consentimiento explícito para enviar los datos a cada aseguradora y no guardarlos más de lo necesario.
- **Reputación:** completar `aseguradoras.json` con datos oficiales de la SSN y mantener el estado regulatorio al día (sanciones, inhibiciones, revocaciones).
