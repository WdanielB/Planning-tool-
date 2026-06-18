// Dashboard: resumen de contadores + lista de órdenes activas con su retraso.
const Dashboard = {
  render(container) {
    container.innerHTML = "";
    const ordenes = App.state.ordenes;

    // Resumen por proceso (tabla)
    const m = App.state.metricas || {};
    const resumen = el("div", { class: "card" }, [
      el("h2", {}, "Resumen por proceso"),
      el("div", { class: "card-body" }, [this._tablaProcesos(m.linea_tiempo || [])]),
    ]);
    container.appendChild(resumen);

    // Órdenes
    const card = el("div", { class: "card" }, [el("h2", {}, `Órdenes (${ordenes.length})`)]);
    const body = el("div", { class: "card-body" });
    if (!ordenes.length) {
      body.appendChild(el("div", { class: "empty" }, "No hay órdenes. Crea una en la pestaña Base de datos."));
    } else {
      body.appendChild(this._tablaOrdenes(ordenes));
    }
    card.appendChild(body);
    container.appendChild(card);
  },

  _tablaProcesos(linea) {
    if (!linea.length) return el("div", { class: "empty" }, "Sin datos.");
    const rows = linea.map((p) => {
      const delta = p.real - p.estimado;
      return el("tr", {}, [
        el("td", {}, p.proceso),
        el("td", { class: "num" }, fmtMin(p.estimado)),
        el("td", { class: "num" }, fmtMin(p.real)),
        el("td", { class: "num " + (delta > 0 ? "neg" : delta < 0 ? "pos" : "") },
          (delta > 0 ? "+" : delta < 0 ? "−" : "") + fmtMin(Math.abs(delta))),
        el("td", { class: "num" }, `${p.terminados}/${p.total}`),
      ]);
    });
    return el("table", {}, [
      el("thead", {}, el("tr", {}, [
        el("th", {}, "Proceso"),
        el("th", { class: "num" }, "Estimado"),
        el("th", { class: "num" }, "Real"),
        el("th", { class: "num" }, "Δ"),
        el("th", { class: "num" }, "Terminados"),
      ])),
      el("tbody", {}, rows),
    ]);
  },

  _tablaOrdenes(ordenes) {
    const rows = ordenes.map((o) => {
      const r = o.retraso;
      return el("tr", {}, [
        el("td", {}, el("span", { class: "kcode" }, o.codigo_orden)),
        el("td", {}, `${o.modelo_codigo} · ${o.modelo_nombre || ""}`.trim()),
        el("td", { class: "num" }, String(o.cantidad)),
        el("td", {}, el("span", { class: "chip " + o.estado }, o.estado.replace("_", " "))),
        el("td", { class: "num" }, `${o.procesos_terminados}/${o.procesos_total}`),
        el("td", { class: "num" }, fmtMin(o.total_estimado)),
        el("td", { class: "num" }, fmtMin(o.total_real)),
        el("td", { class: "num " + (r > 0 ? "neg" : r < 0 ? "pos" : "") },
          (r > 0 ? "+" : r < 0 ? "−" : "") + fmtMin(Math.abs(r))),
      ]);
    });
    return el("table", {}, [
      el("thead", {}, el("tr", {}, [
        el("th", {}, "Orden"),
        el("th", {}, "Modelo"),
        el("th", { class: "num" }, "Cant"),
        el("th", {}, "Estado"),
        el("th", { class: "num" }, "Avance"),
        el("th", { class: "num" }, "Estimado"),
        el("th", { class: "num" }, "Real"),
        el("th", { class: "num" }, "Retraso"),
      ])),
      el("tbody", {}, rows),
    ]);
  },
};
