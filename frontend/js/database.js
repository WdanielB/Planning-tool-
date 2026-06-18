// Base de datos: administración de modelos (códigos) y órdenes.
const Database = {
  editModeloId: null,

  render(container) {
    container.innerHTML = "";
    container.appendChild(this._modeloForm());
    container.appendChild(this._modelosTabla());
    container.appendChild(this._ordenForm());
    container.appendChild(this._ordenesTabla());
  },

  // ---- Modelos ----
  _modeloForm() {
    const editing = this.editModeloId
      ? App.state.modelos.find((m) => m.id === this.editModeloId)
      : null;
    const procesos = App.state.procesos;

    const codigo = el("input", { type: "text", value: editing ? editing.codigo : "", placeholder: "B-100" });
    const nombre = el("input", { type: "text", value: editing ? editing.nombre : "", placeholder: "Baranda recta 1m" });
    const desc = el("input", { type: "text", value: editing ? editing.descripcion : "", placeholder: "Descripción" });

    const inputs = {};
    const procRow = el("div", { class: "row" });
    for (const p of procesos) {
      const est = editing ? (editing.estimados.find((e) => e.proceso_id === p.id) || {}).minutos_estimados : 0;
      const inp = el("input", { type: "number", min: "0", step: "1", value: est || 0 });
      inputs[p.id] = inp;
      procRow.appendChild(el("label", { class: "field" }, [p.nombre + " (min)", inp]));
    }

    const guardar = el("button", { class: "btn primary", onclick: async () => {
      const payload = {
        codigo: codigo.value.trim(),
        nombre: nombre.value.trim(),
        descripcion: desc.value.trim(),
        estimados: procesos.map((p) => ({ proceso_id: p.id, minutos_estimados: parseFloat(inputs[p.id].value) || 0 })),
      };
      if (!payload.codigo) { alert("El código es obligatorio"); return; }
      try {
        if (this.editModeloId) await API.actualizarModelo(this.editModeloId, payload);
        else await API.crearModelo(payload);
        this.editModeloId = null;
        await App.refresh();
      } catch (e) { alert("Error: " + e.message); }
    }}, this.editModeloId ? "Guardar cambios" : "Crear modelo");

    const acciones = [guardar];
    if (this.editModeloId) {
      acciones.push(el("button", { class: "btn", onclick: () => { this.editModeloId = null; App.renderActive(); } }, "Cancelar"));
    }

    return el("div", { class: "card" }, [
      el("h2", {}, this.editModeloId ? "Editar modelo (código)" : "Nuevo modelo (código)"),
      el("div", { class: "card-body" }, [
        el("div", { class: "row" }, [
          el("label", { class: "field" }, ["Código", codigo]),
          el("label", { class: "field" }, ["Nombre", nombre]),
          el("label", { class: "field" }, ["Descripción", desc]),
        ]),
        el("div", { style: "height:10px" }),
        procRow,
        el("div", { style: "height:10px" }),
        el("div", { class: "row" }, acciones),
      ]),
    ]);
  },

  _modelosTabla() {
    const modelos = App.state.modelos;
    const procesos = App.state.procesos;
    const card = el("div", { class: "card" }, [el("h2", {}, `Modelos (${modelos.length})`)]);
    const body = el("div", { class: "card-body" });
    if (!modelos.length) {
      body.appendChild(el("div", { class: "empty" }, "Aún no hay modelos."));
    } else {
      const head = [el("th", {}, "Código"), el("th", {}, "Nombre")];
      for (const p of procesos) head.push(el("th", { class: "num" }, p.nombre));
      head.push(el("th", { class: "num" }, "Total"), el("th", {}, ""));

      const rows = modelos.map((m) => {
        const tds = [
          el("td", {}, el("span", { class: "kcode" }, m.codigo)),
          el("td", {}, m.nombre || ""),
        ];
        for (const p of procesos) {
          const e = m.estimados.find((x) => x.proceso_id === p.id) || {};
          tds.push(el("td", { class: "num" }, fmtMin(e.minutos_estimados || 0)));
        }
        tds.push(el("td", { class: "num" }, fmtMin(m.total_estimado)));
        tds.push(el("td", {}, el("div", { class: "row" }, [
          el("button", { class: "btn sm", onclick: () => { this.editModeloId = m.id; App.renderActive(); window.scrollTo(0, 0); } }, "Editar"),
          el("button", { class: "btn sm danger", onclick: async () => {
            if (!confirm(`¿Eliminar modelo ${m.codigo}?`)) return;
            try { await API.eliminarModelo(m.id); await App.refresh(); } catch (e) { alert("Error: " + e.message); }
          } }, "Eliminar"),
        ])));
        return el("tr", {}, tds);
      });

      body.appendChild(el("table", {}, [
        el("thead", {}, el("tr", {}, head)),
        el("tbody", {}, rows),
      ]));
    }
    card.appendChild(body);
    return card;
  },

  // ---- Órdenes ----
  _ordenForm() {
    const modelos = App.state.modelos;
    const sel = el("select", {});
    if (!modelos.length) {
      sel.appendChild(el("option", { value: "" }, "— crea un modelo primero —"));
    } else {
      for (const m of modelos) sel.appendChild(el("option", { value: m.id }, `${m.codigo} · ${m.nombre || ""}`.trim()));
    }
    const cant = el("input", { type: "number", min: "1", step: "1", value: "1" });
    const codigoOrden = el("input", { type: "text", placeholder: "(auto)" });
    const fecha = el("input", { type: "date" });
    const notas = el("input", { type: "text", placeholder: "Notas" });

    const crear = el("button", { class: "btn primary", onclick: async () => {
      if (!modelos.length) { alert("Primero crea un modelo"); return; }
      const payload = {
        modelo_id: parseInt(sel.value, 10),
        cantidad: parseInt(cant.value, 10) || 1,
        codigo_orden: codigoOrden.value.trim() || null,
        fecha_entrega_objetivo: fecha.value || null,
        notas: notas.value.trim(),
      };
      try { await API.crearOrden(payload); codigoOrden.value = ""; notas.value = ""; await App.refresh(); }
      catch (e) { alert("Error: " + e.message); }
    }}, "Crear orden");

    return el("div", { class: "card" }, [
      el("h2", {}, "Nueva orden de producción"),
      el("div", { class: "card-body" }, [
        el("div", { class: "row" }, [
          el("label", { class: "field" }, ["Modelo", sel]),
          el("label", { class: "field" }, ["Cantidad", cant]),
          el("label", { class: "field" }, ["Código orden", codigoOrden]),
          el("label", { class: "field" }, ["Entrega objetivo", fecha]),
          el("label", { class: "field" }, ["Notas", notas]),
          el("div", {}, crear),
        ]),
      ]),
    ]);
  },

  _ordenesTabla() {
    const ordenes = App.state.ordenes;
    const card = el("div", { class: "card" }, [el("h2", {}, `Órdenes (${ordenes.length})`)]);
    const body = el("div", { class: "card-body" });
    if (!ordenes.length) {
      body.appendChild(el("div", { class: "empty" }, "Aún no hay órdenes."));
    } else {
      const rows = ordenes.map((o) => el("tr", {}, [
        el("td", {}, el("span", { class: "kcode" }, o.codigo_orden)),
        el("td", {}, o.modelo_codigo),
        el("td", { class: "num" }, String(o.cantidad)),
        el("td", {}, el("span", { class: "chip " + o.estado }, o.estado.replace("_", " "))),
        el("td", {}, o.fecha_entrega_objetivo || "—"),
        el("td", { class: "num" }, fmtMin(o.total_estimado)),
        el("td", { class: "num" }, fmtMin(o.total_real)),
        el("td", {}, el("button", { class: "btn sm danger", onclick: async () => {
          if (!confirm(`¿Eliminar orden ${o.codigo_orden}?`)) return;
          try { await API.eliminarOrden(o.id); await App.refresh(); } catch (e) { alert("Error: " + e.message); }
        } }, "Eliminar")),
      ]));
      body.appendChild(el("table", {}, [
        el("thead", {}, el("tr", {}, [
          el("th", {}, "Orden"), el("th", {}, "Modelo"), el("th", { class: "num" }, "Cant"),
          el("th", {}, "Estado"), el("th", {}, "Entrega"), el("th", { class: "num" }, "Estimado"),
          el("th", { class: "num" }, "Real"), el("th", {}, ""),
        ])),
        el("tbody", {}, rows),
      ]));
    }
    card.appendChild(body);
    return card;
  },
};
