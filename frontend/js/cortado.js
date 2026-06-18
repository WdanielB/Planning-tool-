// Módulo Cortado: importar plan, seguir cortes y proyectar la entrega en vivo.
const Cortado = {
  trabajoId: null,
  detail: null,
  cfg: null,

  async render(container) {
    container.innerHTML = "Cargando…";
    let trabajos, cfg;
    try {
      [trabajos, cfg] = await Promise.all([API.trabajos(), API.cfgGet()]);
    } catch (e) {
      container.innerHTML = "";
      container.appendChild(el("div", { class: "empty" }, "Error: " + e.message));
      return;
    }
    this.cfg = cfg;
    if (trabajos.length && !trabajos.find((t) => t.id === this.trabajoId)) {
      this.trabajoId = trabajos[0].id;
    }
    this.detail = this.trabajoId ? await API.trabajo(this.trabajoId) : null;

    container.innerHTML = "";
    container.appendChild(this._barra(trabajos));
    if (!this.detail) {
      container.appendChild(el("div", { class: "card" }, [
        el("div", { class: "card-body" }, [
          el("div", { class: "empty" }, "No hay planes de corte. Importa un Excel (hojas REQUERIMIENTO + OPTIMIZACION)."),
        ]),
      ]));
      return;
    }
    container.appendChild(this._resumenCard());
    container.appendChild(this._configCard());
    container.appendChild(this._eventosCard());
    container.appendChild(this._tubosCard());
  },

  // ---- Barra: selector de trabajo + importar ----
  _barra(trabajos) {
    const sel = el("select", { onchange: (e) => { this.trabajoId = parseInt(e.target.value, 10); App.renderActive(); } });
    for (const t of trabajos) sel.appendChild(el("option", { value: t.id }, t.nombre));
    sel.value = this.trabajoId || "";

    const file = el("input", { type: "file", accept: ".xlsx" });
    const importar = el("button", { class: "btn primary", onclick: async () => {
      if (!file.files.length) { alert("Elige un archivo .xlsx"); return; }
      importar.disabled = true; importar.textContent = "Importando…";
      try {
        const r = await API.importarExcel(file.files[0], "");
        this.trabajoId = r.trabajo_id;
        let msg = `Importado: ${r.tubos} tubos, ${r.cortes} cortes, ${r.piezas_requeridas} piezas.`;
        if (r.advertencia) msg += "\n⚠ " + r.advertencia;
        alert(msg);
        await App.refresh();
      } catch (e) { alert("Error: " + e.message); }
      finally { importar.disabled = false; importar.textContent = "Importar Excel"; }
    }}, "Importar Excel");

    const acciones = [];
    if (trabajos.length) {
      acciones.push(el("label", { class: "field" }, ["Plan de corte", sel]));
      acciones.push(el("button", { class: "btn sm danger", onclick: async () => {
        if (!confirm("¿Eliminar este plan de corte?")) return;
        try { await API.eliminarTrabajo(this.trabajoId); this.trabajoId = null; await App.refresh(); }
        catch (e) { alert("Error: " + e.message); }
      } }, "Eliminar plan"));
    }

    return el("div", { class: "card" }, [
      el("h2", {}, "Cortado · Plan de corte"),
      el("div", { class: "card-body" }, [
        el("div", { class: "row" }, [
          ...acciones,
          el("div", { class: "spacer" }),
          el("label", { class: "field" }, ["Archivo Excel", file]),
          el("div", {}, importar),
        ]),
      ]),
    ]);
  },

  // ---- Resumen + proyección ----
  _resumenCard() {
    const r = this.detail.resumen;
    const c = (label, valor, cls) =>
      el("div", { class: "contador", style: "min-width:120px;text-align:left" }, [
        el("span", { class: "c-label" }, label),
        el("span", { class: "c-valor " + (cls || ""), id: "res-" + label.replace(/\W/g, "") }, valor),
      ]);

    const retr = r.retraso_dias;
    const grid = el("div", { class: "row", style: "gap:8px;flex-wrap:wrap" }, [
      c("Avance", `${r.avance_pct}%`),
      c("Cortes", `${r.cortes_hechos}/${r.cortes_total}`),
      c("Estimado", fmtMin(r.minutos_estimado)),
      c("Realizado", fmtMin(r.minutos_realizado)),
      c("Restante", fmtMin(r.minutos_restante) + (r.override_activo ? " *" : "")),
      c("Demoras", fmtMin(r.demoras_min), r.demoras_min > 0 ? "neg" : ""),
    ]);

    const fechas = el("div", { class: "row", style: "gap:8px;margin-top:10px;flex-wrap:wrap" }, [
      el("div", { class: "contador", style: "min-width:170px;text-align:left" }, [
        el("span", { class: "c-label" }, "Entrega plan"),
        el("span", { class: "c-valor", style: "font-size:14px" }, r.entrega_plan),
      ]),
      el("div", { class: "contador", style: "min-width:170px;text-align:left" }, [
        el("span", { class: "c-label" }, "Entrega proyectada (vivo)"),
        el("span", { class: "c-valor " + (retr > 0.01 ? "neg" : retr < -0.01 ? "pos" : ""), style: "font-size:14px", id: "res-proyectada" }, r.entrega_proyectada),
      ]),
      el("div", { class: "contador", style: "min-width:120px;text-align:left" }, [
        el("span", { class: "c-label" }, "Retraso"),
        el("span", { class: "c-valor " + (retr > 0.01 ? "neg" : retr < -0.01 ? "pos" : ""), id: "res-retraso" },
          (retr > 0 ? "+" : retr < 0 ? "−" : "") + Math.abs(retr).toFixed(1) + " d"),
      ]),
    ]);

    return el("div", { class: "card" }, [
      el("h2", {}, "Resumen del cortado"),
      el("div", { class: "card-body" }, [grid, fechas]),
    ]);
  },

  // refresca solo los números del resumen tras una acción
  _paintResumen(r) {
    this.detail.resumen = r;
    const set = (label, v) => { const n = document.getElementById("res-" + label); if (n) n.textContent = v; };
    set("Avance", `${r.avance_pct}%`);
    set("Cortes", `${r.cortes_hechos}/${r.cortes_total}`);
    set("Estimado", fmtMin(r.minutos_estimado));
    set("Realizado", fmtMin(r.minutos_realizado));
    set("Restante", fmtMin(r.minutos_restante) + (r.override_activo ? " *" : ""));
    set("Demoras", fmtMin(r.demoras_min));
    const proy = document.getElementById("res-proyectada");
    if (proy) proy.textContent = r.entrega_proyectada;
    const retr = document.getElementById("res-retraso");
    if (retr) {
      const d = r.retraso_dias;
      retr.textContent = (d > 0 ? "+" : d < 0 ? "−" : "") + Math.abs(d).toFixed(1) + " d";
      retr.className = "c-valor " + (d > 0.01 ? "neg" : d < -0.01 ? "pos" : "");
    }
  },

  // ---- Configuración jornada + tiempo/corte + override ----
  _configCard() {
    const cfg = this.cfg;
    const t = this.detail;
    const minCorte = el("input", { type: "number", min: "0.1", step: "0.1", value: t.minutos_por_corte });
    const horas = el("input", { type: "number", min: "1", step: "0.5", value: cfg.horas_por_dia });
    const dias = el("input", { type: "text", value: cfg.dias_laborables, style: "width:110px", title: "ISO: 1=Lun … 7=Dom" });
    const hora = el("input", { type: "time", value: cfg.hora_inicio });
    const inicio = el("input", { type: "date", value: (t.fecha_inicio || "").slice(0, 10) });

    const guardar = el("button", { class: "btn primary", onclick: async () => {
      try {
        await API.cfgSet({
          horas_por_dia: parseFloat(horas.value) || 8,
          dias_laborables: dias.value.trim(),
          hora_inicio: hora.value || "08:00",
        });
        await API.actualizarTrabajo(t.id, {
          minutos_por_corte: parseFloat(minCorte.value) || t.minutos_por_corte,
          fecha_inicio: inicio.value ? inicio.value + " 08:00:00" : t.fecha_inicio,
        });
        await App.refresh();
      } catch (e) { alert("Error: " + e.message); }
    }}, "Guardar");

    // Override manual del tiempo restante
    const ov = el("input", { type: "number", min: "0", step: "1", placeholder: "minutos", style: "width:100px" });
    const aplicarOv = el("button", { class: "btn sm", onclick: async () => {
      const v = parseFloat(ov.value);
      if (isNaN(v)) { alert("Ingresa minutos"); return; }
      try { this._paintResumen((await API.actualizarTrabajo(t.id, { minutos_restantes_override: v })).resumen); ov.value=""; }
      catch (e) { alert("Error: " + e.message); }
    }}, "Fijar restante");
    const quitarOv = el("button", { class: "btn sm", onclick: async () => {
      try { this._paintResumen((await API.actualizarTrabajo(t.id, { limpiar_override: true })).resumen); }
      catch (e) { alert("Error: " + e.message); }
    }}, "Quitar override");

    return el("div", { class: "card" }, [
      el("h2", {}, "Configuración (jornada y tiempo de corte)"),
      el("div", { class: "card-body" }, [
        el("div", { class: "row" }, [
          el("label", { class: "field" }, ["Min/corte", minCorte]),
          el("label", { class: "field" }, ["Horas/día", horas]),
          el("label", { class: "field" }, ["Días (ISO)", dias]),
          el("label", { class: "field" }, ["Hora inicio", hora]),
          el("label", { class: "field" }, ["Inicio cortado", inicio]),
          el("div", {}, guardar),
        ]),
        el("div", { class: "row", style: "margin-top:10px;align-items:center" }, [
          el("span", { class: "muted" }, "Ajuste manual del tiempo restante:"),
          ov, aplicarOv, quitarOv,
          t.minutos_restantes_override != null
            ? el("span", { class: "chip en_progreso" }, "override activo")
            : null,
        ]),
      ]),
    ]);
  },

  // ---- Eventos / paradas ----
  _eventosCard() {
    const t = this.detail;
    const tipo = el("select", {}, ["tardanza", "ausencia", "otra_tarea", "mantenimiento", "parada"].map((x) => el("option", { value: x }, x)));
    const min = el("input", { type: "number", min: "0", step: "1", placeholder: "min", style: "width:90px" });
    const desc = el("input", { type: "text", placeholder: "Descripción" });
    const add = el("button", { class: "btn primary", onclick: async () => {
      const m = parseFloat(min.value);
      if (isNaN(m) || m < 0) { alert("Ingresa los minutos"); return; }
      try { await API.crearEvento(t.id, { tipo: tipo.value, minutos: m, descripcion: desc.value.trim() }); await App.renderActive(); }
      catch (e) { alert("Error: " + e.message); }
    }}, "Registrar");

    const body = el("div", { class: "card-body" }, [
      el("div", { class: "row" }, [
        el("label", { class: "field" }, ["Tipo", tipo]),
        el("label", { class: "field" }, ["Minutos", min]),
        el("label", { class: "field", style: "flex:1" }, ["Descripción", desc]),
        el("div", {}, add),
      ]),
    ]);

    if (t.eventos.length) {
      const rows = t.eventos.map((e) => el("tr", {}, [
        el("td", {}, (e.ocurrido_en || "").slice(0, 16)),
        el("td", {}, el("span", { class: "chip" }, e.tipo)),
        el("td", { class: "num neg" }, "+" + fmtMin(e.minutos)),
        el("td", {}, e.descripcion || ""),
        el("td", {}, el("button", { class: "btn sm danger", onclick: async () => {
          try { await API.eliminarEvento(e.id); await App.renderActive(); } catch (er) { alert("Error: " + er.message); }
        } }, "×")),
      ]));
      body.appendChild(el("div", { style: "margin-top:10px" }, el("table", {}, [
        el("thead", {}, el("tr", {}, [
          el("th", {}, "Cuándo"), el("th", {}, "Tipo"), el("th", { class: "num" }, "Demora"), el("th", {}, "Descripción"), el("th", {}, ""),
        ])),
        el("tbody", {}, rows),
      ])));
    } else {
      body.appendChild(el("div", { class: "empty", style: "margin-top:8px" }, "Sin eventos registrados."));
    }

    return el("div", { class: "card" }, [el("h2", {}, "Paradas / ajustes en tiempo real"), body]);
  },

  // ---- Tubos y cortes ----
  _tubosCard() {
    const t = this.detail;
    const wrap = el("div", { class: "tubos-grid" });
    for (const tubo of t.tubos) {
      const chips = el("div", { class: "cortes-chips" });
      for (const corte of tubo.cortes) {
        chips.appendChild(this._chip(corte));
      }
      const head = el("h3", {}, [
        el("span", {}, `Tubo ${tubo.numero}`),
        el("span", { class: "muted", id: `tubo-cnt-${tubo.id}` }, `${tubo.cortes_hechos}/${tubo.cortes_total}`),
      ]);
      const btns = el("div", { class: "row", style: "padding:6px 8px;gap:4px" }, [
        el("button", { class: "btn sm", onclick: () => this._marcarTubo(tubo, true) }, "Marcar todo"),
        el("button", { class: "btn sm", onclick: () => this._marcarTubo(tubo, false) }, "Limpiar"),
        el("span", { class: "muted", style: "margin-left:auto;font-size:11px" }, `sobra ${tubo.sobrante_mm}mm`),
      ]);
      wrap.appendChild(el("div", { class: "tubo-card" }, [head, chips, btns]));
    }
    return el("div", { class: "card" }, [
      el("h2", {}, [el("span", {}, `Tubos (${t.tubos.length})`), el("span", { class: "muted", style: "font-weight:400" }, "click en un corte = cortado")]),
      el("div", { class: "card-body" }, [wrap]),
    ]);
  },

  _chip(corte) {
    const c = el("span", {
      class: "corte-chip" + (corte.estado === "cortado" ? " hecho" : ""),
      "data-id": corte.id,
      title: corte.codigo || "",
      onclick: async (e) => {
        const node = e.currentTarget;
        try {
          const r = await API.toggleCorte(corte.id);
          node.classList.toggle("hecho");
          this._paintResumen(r);
          this._actualizarConteoTubo(corte.tubo_id);
        } catch (er) { alert("Error: " + er.message); }
      },
    }, String(corte.longitud_mm));
    return c;
  },

  _actualizarConteoTubo(tuboId) {
    const tubo = this.detail.tubos.find((t) => t.id === tuboId);
    if (!tubo) return;
    // recontar desde el DOM
    const card = document.getElementById(`tubo-cnt-${tuboId}`);
    if (!card) return;
    const chips = card.closest(".tubo-card").querySelectorAll(".corte-chip");
    const hechos = card.closest(".tubo-card").querySelectorAll(".corte-chip.hecho").length;
    card.textContent = `${hechos}/${chips.length}`;
  },

  async _marcarTubo(tubo, hecho) {
    try {
      const r = await API.marcarTubo(tubo.id, hecho);
      this._paintResumen(r);
      // actualizar chips de ese tubo en el DOM
      const card = document.getElementById(`tubo-cnt-${tubo.id}`).closest(".tubo-card");
      card.querySelectorAll(".corte-chip").forEach((ch) => ch.classList.toggle("hecho", hecho));
      this._actualizarConteoTubo(tubo.id);
    } catch (e) { alert("Error: " + e.message); }
  },
};
