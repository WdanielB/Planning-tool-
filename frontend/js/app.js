// Orquestador: estado global, navegación entre tabs y refresco de datos.
const App = {
  state: {
    codigo: "",
    procesos: [],
    modelos: [],
    ordenes: [],
    metricas: null,
    fetchTime: 0,
  },
  activeTab: "dashboard",

  async load() {
    const [procesos, modelos, ordenes, metricas] = await Promise.all([
      API.procesos(),
      API.modelos(),
      API.ordenes(),
      API.metricas(this.state.codigo),
    ]);
    this.state.procesos = procesos;
    this.state.modelos = modelos;
    this.state.ordenes = this.state.codigo
      ? ordenes.filter((o) => o.modelo_codigo === this.state.codigo)
      : ordenes;
    this.state.metricas = metricas;
    this.state.fetchTime = Date.now();
  },

  async refresh() {
    try {
      await this.load();
    } catch (e) {
      console.error(e);
      alert("Error cargando datos: " + e.message);
      return;
    }
    this.renderTopbar();
    this.renderFiltro();
    this.renderActive();
  },

  renderActive() {
    if (this.activeTab === "dashboard") return Dashboard.render(document.getElementById("tab-dashboard"));
    if (this.activeTab === "cortado") return Cortado.render(document.getElementById("tab-cortado"));
    if (this.activeTab === "kanban") return Kanban.render(document.getElementById("tab-kanban"));
    if (this.activeTab === "gantt") return Gantt.render(document.getElementById("tab-gantt"));
    if (this.activeTab === "codigos") return Codigos.render(document.getElementById("tab-codigos"));
    if (this.activeTab === "database") return Database.render(document.getElementById("tab-database"));
  },

  renderFiltro() {
    const sel = document.getElementById("filtro-codigo");
    const actual = this.state.codigo;
    sel.innerHTML = "";
    sel.appendChild(el("option", { value: "" }, "Todos"));
    for (const m of this.state.modelos) {
      sel.appendChild(el("option", { value: m.codigo }, `${m.codigo} · ${m.nombre || ""}`.trim()));
    }
    sel.value = actual;
  },

  renderTopbar() {
    const m = this.state.metricas || {};
    document.getElementById("c-estimado").textContent = fmtMin(m.total_estimado);
    document.getElementById("c-real").textContent = fmtMin(m.total_real);

    const retr = document.getElementById("c-retraso");
    const r = m.retraso || 0;
    retr.textContent = (r > 0 ? "+" : r < 0 ? "−" : "") + fmtMin(Math.abs(r));
    retr.className = "c-valor " + (r > 0 ? "neg" : r < 0 ? "pos" : "");

    const ord = m.ordenes || {};
    document.getElementById("c-ordenes").textContent =
      `${m.ordenes_total || 0}`;
    document.getElementById("c-ordenes").title =
      `Pendientes: ${ord.pendiente || 0} · En proceso: ${ord.en_proceso || 0} · Entregadas: ${ord.entregado || 0}`;

    // Línea de tiempo
    const tl = document.getElementById("timeline");
    tl.innerHTML = "";
    const pasos = (m.linea_tiempo || []);
    if (!pasos.length) {
      tl.appendChild(el("div", { class: "empty" }, "Sin datos. Crea modelos y órdenes."));
      return;
    }
    for (const p of pasos) {
      const pct = p.estimado ? Math.min(100, (p.real / p.estimado) * 100) : (p.terminados ? 100 : 0);
      const completo = p.total ? Math.round((p.terminados / p.total) * 100) : 0;
      tl.appendChild(
        el("div", { class: "tl-step" }, [
          el("div", { class: "tl-nombre" }, [
            el("span", {}, p.proceso),
            el("span", {}, `${completo}%`),
          ]),
          el("div", { class: "tl-bar" }, [el("span", { style: `width:${pct}%` })]),
          el("div", { class: "tl-nums" }, [
            document.createTextNode(fmtMin(p.real) + " "),
            el("span", { class: "r" }, "/ " + fmtMin(p.estimado)),
          ]),
        ])
      );
    }
  },

  switchTab(name) {
    this.activeTab = name;
    document.querySelectorAll(".tab").forEach((t) =>
      t.classList.toggle("active", t.dataset.tab === name)
    );
    document.querySelectorAll(".tab-panel").forEach((p) =>
      p.classList.toggle("active", p.id === "tab-" + name)
    );
    this.renderActive();
  },
};

// Ticker para cronómetros en vivo (solo actualiza textos .cron-live)
setInterval(() => {
  const elapsedMin = (Date.now() - App.state.fetchTime) / 60000;
  document.querySelectorAll(".cron-live[data-base]").forEach((node) => {
    const base = parseFloat(node.dataset.base);
    node.textContent = fmtMin(base + elapsedMin);
  });
}, 1000);

// Refresco periódico suave (recoge tiempos del servidor).
// En la pestaña Cortado no se re-renderiza para no perder el avance manual;
// sus acciones ya actualizan el resumen en vivo.
setInterval(() => { if (App.activeTab !== "cortado" && App.activeTab !== "codigos") App.refresh(); }, 15000);

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".tab").forEach((t) =>
    t.addEventListener("click", () => App.switchTab(t.dataset.tab))
  );
  document.getElementById("filtro-codigo").addEventListener("change", (e) => {
    App.state.codigo = e.target.value;
    App.refresh();
  });
  App.refresh();
});
