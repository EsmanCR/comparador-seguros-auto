const EXTRAS = {
  grua_300km: "Grúa +300 km", auto_sustituto: "Auto sustituto", paises_limitrofes: "Países limítrofes",
  ruedas_cerraduras: "Ruedas y cerraduras", reposicion_0km: "Reposición 0 km",
  asistencia_legal_viajero: "Asistencia legal y al viajero", granizo: "Granizo", cristales: "Cristales",
};
const pesos = (n) => n == null ? "—" : "$ " + Math.round(n).toLocaleString("es-AR");
let sugerido = null;
let filas = [];

async function iniciar() {
  const estado = await (await fetch("/api/estado")).json();
  document.getElementById("aviso-demo").hidden = !estado.demo;

  const { preguntas } = await (await fetch("/api/preguntas")).json();
  const form = document.getElementById("form-preguntas");
  for (const p of preguntas) {
    const div = document.createElement("div");
    div.className = "pregunta";
    div.innerHTML = `<p>${p.texto}</p>` + p.opciones.map((o, i) =>
      `<label><input type="radio" name="${p.id}" value='${JSON.stringify(o.valor)}' ${i === 0 ? "required" : ""}> ${o.texto}</label>`
    ).join("");
    form.appendChild(div);
  }
  const boton = document.createElement("button");
  boton.textContent = "Ver qué cobertura me conviene";
  form.appendChild(boton);
  form.addEventListener("submit", enviarPreguntas);
  document.getElementById("form-datos").addEventListener("submit", cotizar);
  document.getElementById("orden").addEventListener("change", dibujar);
  document.getElementById("solo-sugerido").addEventListener("change", dibujar);
}

async function enviarPreguntas(ev) {
  ev.preventDefault();
  const datos = {};
  for (const [k, v] of new FormData(ev.target)) datos[k] = JSON.parse(v);
  const r = await (await fetch("/api/sugerencia", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(datos),
  })).json();
  sugerido = r.tipo;
  const caja = document.getElementById("sugerencia");
  caja.innerHTML = `<strong>Te sugerimos: ${r.nombre}</strong><ul>${r.motivos.map((m) => `<li>${m}</li>`).join("")}</ul>`;
  caja.hidden = false;
  document.getElementById("paso-datos").hidden = false;
  document.getElementById("paso-datos").scrollIntoView({ behavior: "smooth" });
}

async function cotizar(ev) {
  ev.preventDefault();
  const f = new FormData(ev.target);
  const datos = Object.fromEntries(f);
  for (const k of ["es_0km", "gnc", "guarda_garage"]) datos[k] = f.has(k);
  datos.anio = Number(datos.anio);
  if (!datos.sexo) delete datos.sexo;

  document.getElementById("paso-resultados").hidden = false;
  document.getElementById("cargando").hidden = false;
  document.getElementById("tabla").hidden = true;
  const { id } = await (await fetch("/api/cotizar", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(datos),
  })).json();
  seguir(id);
}

const ESTADOS = { cotizando: "cotizando...", esperando_vos: "te necesita", listo: "listo", error: "no se pudo" };

async function seguir(id) {
  const r = await (await fetch(`/api/cotizar/${id}`)).json();
  document.getElementById("avance").innerHTML = r.proveedores.map((p) =>
    `<li class="${p.estado}"><strong>${p.nombre}</strong>: ${ESTADOS[p.estado] || p.estado}` +
    `${p.aviso ? ` <span class="aviso-persona">${p.aviso}</span>` : ""}</li>`).join("");
  filas = r.resultados || [];
  document.getElementById("fallas").innerHTML = (r.fallas || [])
    .map((x) => `<li>${x.aseguradora}: no se pudo cotizar (${x.error})</li>`).join("");
  dibujar();
  if (!r.terminada) {
    setTimeout(() => seguir(id), 1000);
    return;
  }
  document.getElementById("cargando").hidden = true;
  document.getElementById("sin-proveedores").hidden = r.proveedores.length > 0;
}

function valor(f, minPrecio) {
  // Mejor valor: 40 % precio relativo, 30 % beneficios, 30 % reputación.
  const precio = 100 * minPrecio / f.precio_mensual;
  const rep = f.reputacion?.puntaje ?? 50;
  return 0.4 * precio + 0.3 * f.puntaje_beneficios + 0.3 * rep;
}

function dibujar() {
  const orden = document.getElementById("orden").value;
  const solo = document.getElementById("solo-sugerido").checked;
  let lista = filas.filter((f) => !solo || f.tipo === sugerido);
  const minPrecio = Math.min(...lista.map((f) => f.precio_mensual));
  const clave = {
    precio: (f) => f.precio_mensual,
    reputacion: (f) => -(f.reputacion?.puntaje ?? -1),
    beneficios: (f) => -f.puntaje_beneficios,
    valor: (f) => -valor(f, minPrecio),
  }[orden];
  lista = [...lista].sort((a, b) => clave(a) - clave(b));

  const tbody = document.querySelector("#tabla tbody");
  tbody.innerHTML = lista.map((f) => {
    const rep = f.reputacion;
    const repTxt = rep?.estrellas != null
      ? `<span class="puntaje">${rep.estrellas.toLocaleString("es-AR", { minimumFractionDigits: 1 })} / 5</span>${rep.parcial ? '<div class="chico">datos parciales</div>' : ""}`
      : '<span class="chico">sin datos</span>';
    const franq = f.franquicia != null
      ? `${pesos(f.franquicia)}${f.franquicia_pct != null ? `<div class="chico">${f.franquicia_pct.toLocaleString("es-AR", { maximumFractionDigits: 1 })} % de la suma</div>` : ""}`
      : "No aplica";
    return `<tr class="${f.tipo === sugerido ? "sugerido" : ""}">
      <td>${f.aseguradora}</td>
      <td class="chico">${f.fuente}</td>
      <td>${repTxt}</td>
      <td>${f.tipo_nombre}<div class="chico">${f.plan}</div></td>
      <td class="num">${pesos(f.precio_mensual)}<div class="chico">Suma: ${pesos(f.suma_asegurada)}</div></td>
      <td class="num">${franq}</td>
      <td><span class="puntaje">${f.puntaje_beneficios} / 100</span><div class="chico">${f.extras.map((e) => EXTRAS[e] || e).join(", ")}</div></td>
      <td class="chico">${f.condiciones.join("<br>")}</td>
      <td>${f.url_contratar ? `<a href="${f.url_contratar}" target="_blank" rel="noopener">Ir al sitio</a>` : ""}</td>
    </tr>`;
  }).join("");
  document.getElementById("tabla").hidden = lista.length === 0;
}

iniciar();
