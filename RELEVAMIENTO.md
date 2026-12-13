# Relevamiento de cotizadores (12/12/2026, AMBA, VW Gol Trend 2018, CP 1425)

| Aseguradora | Cotizador online | Datos que pide | Barrera antes del precio |
| --- | --- | --- | --- |
| Federación Patronal | No tiene; vende por productores | — | No hay precio online |
| Sancor | https://cotiza.sancorseguros.com.ar/Quote/Auto (7 pasos) | Marca, año, modelo/versión, garage, localidad (CP), GNC y adicionales | Paso 7 exige nombre, apellido, teléfono y email |
| La Caja | https://cotizador.lacaja.com.ar/seguro-auto | Año, marca, modelo, versión, GNC, uso particular | reCAPTCHA en el paso 1 (el plan se ve antes de los datos personales) |
| Mercantil Andina | https://mercantilandina.com.ar/seguro-de-auto/ | Marca, año, modelo, versión, GNC, CP | Pide nombre y teléfono en el mismo formulario |
| Mapfre | https://autos.mapfre.com.ar/ | Patente (o "cotizar sin patente") | Aceptar política de privacidad; reCAPTCHA invisible |
| Rivadavia | https://www.segurosrivadavia.com/cotizador | Nombre, DNI, celular, email, CP | Es un formulario de contacto: llaman después |

Notas técnicas:
- Sancor usa una API JSON propia para listas (ej. `/Quote/api/v1/quote/Models/{MARCA}/{AÑO}/Auto`).
- La Caja usa `/api/auto/listas/modelos?code=...&year=...`.
- Ninguna de las seis muestra precio sin captcha o sin datos de contacto.

## Multicotizadores

| Sitio | Datos que pide antes de los precios | Barrera |
| --- | --- | --- |
| ComparaEnCasa | Marca, año, modelo, versión, GNC, uso en apps, CP, edad, género, email | Email; aceptar términos al tocar "Comparar". Sin captcha visible |
| Segurarse | Patente o marca/modelo/año/versión, nombre, apellido, nacimiento, género, email, teléfono, localidad, CP | Datos de contacto completos; reCAPTCHA invisible |
| 123Seguro | — | Ya no tiene cotizador para personas en Argentina |

## ComparaEnCasa: aseguradoras que cotiza (13/12/2026)

Meridional, Nación, Zurich, Mapfre, Río Uruguay, San Cristóbal, Rivadavia, Allianz, Sancor, Mercantil Andina, Victoria, Norte, La Segunda, HDI, Provincia, Prudencia, La Equitativa, Integrity, Paraná, Nivel, Galeno, Experta, SMG, ATM y Galicia Seguros.

No están: La Caja y Federación Patronal.

Antes de mostrar resultados pide un captcha de Cloudflare ("Verifique que es un ser humano"). Cada plan trae precio mensual, precio de lista y descuento, valor del auto, franquicia (como % del valor o monto), beneficios codificados e indicadores de la aseguradora (financiero, canales), que la app usa para completar la escala de reputación.

## La Caja: flujo completo (13/12/2026)

1. Datos del auto + reCAPTCHA "No soy un robot" (lo resuelve la persona).
2. Código postal, localidad, email y celular obligatorio. Al tocar Cotizar los datos se envían a su CRM (Salesforce), así que es probable que llamen.
3. Planes con el ejemplo (Gol Trend 2018, CABA, suma asegurada $ 16.317.500), precio con 20 % off por 3 meses y débito automático:
   - Terceros Completo: $ 117.203 (lista $ 146.504)
   - Terceros Completo con Granizo: $ 144.485 (lista $ 180.606)
   - Todo Riesgo con franquicia 10 / 5 / 2 / 1 %: $ 169.275 / $ 177.693 / $ 193.687 / $ 212.918
