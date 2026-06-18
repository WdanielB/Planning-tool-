// Wrapper mínimo sobre fetch para la API.
const API = {
  async _req(method, url, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    if (!res.ok) {
      let msg = res.statusText;
      try { msg = (await res.json()).detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    if (res.status === 204) return null;
    return res.json();
  },

  // Procesos
  procesos: () => API._req("GET", "/api/procesos"),

  // Modelos
  modelos: () => API._req("GET", "/api/modelos"),
  crearModelo: (d) => API._req("POST", "/api/modelos", d),
  actualizarModelo: (id, d) => API._req("PUT", `/api/modelos/${id}`, d),
  eliminarModelo: (id) => API._req("DELETE", `/api/modelos/${id}`),

  // Órdenes
  ordenes: () => API._req("GET", "/api/ordenes"),
  crearOrden: (d) => API._req("POST", "/api/ordenes", d),
  actualizarOrden: (id, d) => API._req("PUT", `/api/ordenes/${id}`, d),
  eliminarOrden: (id) => API._req("DELETE", `/api/ordenes/${id}`),
  iniciarCron: (oid, pid) => API._req("POST", `/api/ordenes/${oid}/procesos/${pid}/iniciar`),
  pausarCron: (oid, pid) => API._req("POST", `/api/ordenes/${oid}/procesos/${pid}/pausar`),
  terminarProceso: (oid, pid) => API._req("POST", `/api/ordenes/${oid}/procesos/${pid}/terminar`),
  setManual: (oid, pid, min) => API._req("POST", `/api/ordenes/${oid}/procesos/${pid}/manual`, { minutos_reales: min }),

  // Métricas
  metricas: (codigo) => API._req("GET", "/api/metricas" + (codigo ? `?codigo=${encodeURIComponent(codigo)}` : "")),

  // Códigos (catálogo de barandas con medidas y tiempo)
  codigos: () => API._req("GET", "/api/codigos"),
  guardarCodigos: (payload) => API._req("POST", "/api/codigos/guardar", payload),
  async importarCodigos(file, reemplazar) {
    const fd = new FormData();
    fd.append("archivo", file);
    fd.append("reemplazar", reemplazar ? "true" : "false");
    const res = await fetch("/api/codigos/importar", { method: "POST", body: fd });
    if (!res.ok) {
      let msg = res.statusText;
      try { msg = (await res.json()).detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  },

  // Cortado
  cfgGet: () => API._req("GET", "/api/cortes/config"),
  cfgSet: (d) => API._req("PUT", "/api/cortes/config", d),
  trabajos: () => API._req("GET", "/api/cortes/trabajos"),
  trabajo: (id) => API._req("GET", `/api/cortes/trabajos/${id}`),
  actualizarTrabajo: (id, d) => API._req("PUT", `/api/cortes/trabajos/${id}`, d),
  eliminarTrabajo: (id) => API._req("DELETE", `/api/cortes/trabajos/${id}`),
  toggleCorte: (cid) => API._req("POST", `/api/cortes/corte/${cid}/toggle`),
  marcarTubo: (tid, hecho) => API._req("POST", `/api/cortes/tubo/${tid}/marcar?hecho=${hecho}`),
  crearEvento: (tid, d) => API._req("POST", `/api/cortes/trabajos/${tid}/eventos`, d),
  eliminarEvento: (eid) => API._req("DELETE", `/api/cortes/eventos/${eid}`),
  async importarExcel(file, nombre) {
    const fd = new FormData();
    fd.append("archivo", file);
    const url = "/api/cortes/importar" + (nombre ? `?nombre=${encodeURIComponent(nombre)}` : "");
    const res = await fetch(url, { method: "POST", body: fd });
    if (!res.ok) {
      let msg = res.statusText;
      try { msg = (await res.json()).detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  },
};

// Formateo de minutos -> "1h 23m"
function fmtMin(m) {
  m = Math.round(m || 0);
  if (m < 60) return `${m}m`;
  const h = Math.floor(m / 60);
  const r = m % 60;
  return r ? `${h}h ${r}m` : `${h}h`;
}

function el(tag, attrs = {}, children = []) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k === "html") e.innerHTML = v;
    else if (k.startsWith("on") && typeof v === "function") e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) e.setAttribute(k, v);
  }
  for (const c of [].concat(children)) {
    if (c == null) continue;
    e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  }
  return e;
}
