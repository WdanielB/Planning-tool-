// Códigos: catálogo de barandas (medidas + tiempo) en tabla editable + importación.
const Codigos = {
  rows: null,        // filas cargadas (con ediciones locales sin guardar)
  deleted: [],       // ids marcados para borrar al guardar
  loading: false,
  filtro: "",

  async load() {
    this.rows = await API.codigos();
    this.deleted = [];
  },

  // Tiempo replicando la fórmula de la base: 1.5 + longitud/6000*4.5
  _calc(r) {
    const L = parseFloat(r.longitud_mm) || 0;
    const C = parseInt(r.cantidad, 10) || 0;
    const unit = L > 0 ? Math.round((1.5 + (L / 6000) * 4.5) * 10) / 10 : 0;
    return { total: L * C, unit, tot: Math.round(unit * C * 10) / 10 };
  },

  render(container) {
    if (this.rows === null) {
      container.innerHTML = "";
      container.appendChild(el("div", { class: "empty" }, "Cargando códigos…"));
      if (!this.loading) {
        this.loading = true;
        this.load()
          .then(() => { this.loading = false; this.render(container); })
          .catch((e) => {
            this.loading = false;
            container.innerHTML = "";
            container.appendChild(el("div", { class: "empty" }, "Error cargando códigos: " + e.message));
          });
      }
      return;
    }
    container.innerHTML = "";
    container.appendChild(this._card(container));
  },

  _card(container) {
    const body = el("div", { class: "card-body" });

    // ---- Barra de acciones ----
    const fileInput = el("input", {
      type: "file", accept: ".csv,.xlsx,.xls,.txt", style: "display:none",
      onchange: async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        const reemplazar = confirm(
          "¿Reemplazar TODO el catálogo con el archivo?\n\nAceptar = reemplaza todo\nCancelar = agrega al catálogo existente"
        );
        try {
          const res = await API.importarCodigos(file, reemplazar);
          this.rows = res.codigos;
          this.deleted = [];
          this.render(container);
          alert(`Importados ${res.importados} códigos.`);
        } catch (err) {
          alert("Error importando: " + err.message);
        } finally {
          e.target.value = "";
        }
      },
    });

    const btnAdd = el("button", { class: "btn", onclick: () => {
      this.rows.unshift({ id: null, codigo: "", longitud_mm: 0, cantidad: 1 });
      this.render(container);
    } }, "+ Añadir fila");

    const btnImport = el("button", { class: "btn", onclick: () => fileInput.click() },
      "Importar CSV/Excel");

    const btnSave = el("button", { class: "btn primary", onclick: async () => {
      btnSave.disabled = true;
      btnSave.textContent = "Guardando…";
      try {
        const payload = {
          rows: this.rows
            .filter((r) => (r.codigo || "").trim())
            .map((r) => ({
              id: r.id || null,
              codigo: (r.codigo || "").trim(),
              longitud_mm: parseInt(r.longitud_mm, 10) || 0,
              cantidad: parseInt(r.cantidad, 10) || 1,
            })),
          eliminar: this.deleted,
        };
        this.rows = await API.guardarCodigos(payload);
        this.deleted = [];
        this.render(container);
      } catch (e) {
        alert("Error: " + e.message);
        btnSave.disabled = false;
        btnSave.textContent = "Guardar cambios";
      }
    } }, "Guardar cambios");

    const buscar = el("input", {
      type: "text", placeholder: "Filtrar por código…", value: this.filtro,
      style: "width:180px",
      oninput: (e) => { this.filtro = e.target.value; this._aplicarFiltro(); },
    });

    const acciones = el("div", { class: "row", style: "justify-content:space-between" }, [
      el("div", { class: "row" }, [btnAdd, btnImport, fileInput]),
      el("div", { class: "row" }, [buscar, btnSave]),
    ]);
    body.appendChild(acciones);
    body.appendChild(el("div", { style: "height:10px" }));

    // ---- Tabla ----
    this._trefs = [];
    const head = el("tr", {}, [
      el("th", {}, "Código"),
      el("th", { class: "num" }, "Longitud (mm)"),
      el("th", { class: "num" }, "Cantidad"),
      el("th", { class: "num" }, "Total (mm)"),
      el("th", { class: "num" }, "T. unit (min)"),
      el("th", { class: "num" }, "T. total (min)"),
      el("th", {}, ""),
    ]);

    const tbody = el("tbody", {});
    this.rows.forEach((r) => tbody.appendChild(this._fila(r, container)));

    // Pie con totales
    this._footTot = el("td", { class: "num" }, "");
    this._footTime = el("td", { class: "num" }, "");
    const foot = el("tfoot", {}, el("tr", {}, [
      el("td", { html: "<strong>Total</strong>" }),
      el("td", { class: "num" }, ""),
      el("td", { class: "num", id: "cod-foot-cant" }, ""),
      this._footTot,
      el("td", {}, ""),
      this._footTime,
      el("td", {}, ""),
    ]));

    body.appendChild(el("table", { class: "codigos-tabla" }, [
      el("thead", {}, head), tbody, foot,
    ]));

    this._actualizarPie();
    this._aplicarFiltro();

    return el("div", { class: "card" }, [
      el("h2", {}, [
        el("span", {}, "Códigos de baranda"),
        el("span", { class: "muted", style: "text-transform:none;font-weight:400" },
          "tiempo = 1.5 + longitud/6000 × 4.5 min"),
      ]),
      body,
    ]);
  },

  _fila(r, container) {
    const calc = this._calc(r);

    const totalCell = el("span", {}, String(calc.total));
    const unitCell = el("span", {}, calc.unit.toFixed(1));
    const totCell = el("span", {}, calc.tot.toFixed(1));

    const recompute = () => {
      const c = this._calc(r);
      totalCell.textContent = String(c.total);
      unitCell.textContent = c.unit.toFixed(1);
      totCell.textContent = c.tot.toFixed(1);
      this._actualizarPie();
    };

    const codigo = el("input", {
      type: "text", value: r.codigo || "", style: "width:150px",
      oninput: (e) => { r.codigo = e.target.value; },
    });
    const longitud = el("input", {
      type: "number", min: "0", step: "1", value: r.longitud_mm || 0,
      oninput: (e) => { r.longitud_mm = e.target.value; recompute(); },
    });
    const cantidad = el("input", {
      type: "number", min: "1", step: "1", value: r.cantidad || 1,
      oninput: (e) => { r.cantidad = e.target.value; recompute(); },
    });

    const borrar = el("button", { class: "btn sm danger", onclick: () => {
      if (r.id) this.deleted.push(r.id);
      const i = this.rows.indexOf(r);
      if (i >= 0) this.rows.splice(i, 1);
      this.render(container);
    } }, "Eliminar");

    const tr = el("tr", {}, [
      el("td", {}, codigo),
      el("td", { class: "num" }, longitud),
      el("td", { class: "num" }, cantidad),
      el("td", { class: "num" }, totalCell),
      el("td", { class: "num" }, unitCell),
      el("td", { class: "num" }, totCell),
      el("td", {}, borrar),
    ]);
    this._trefs.push({ tr, row: r });
    return tr;
  },

  _actualizarPie() {
    if (!this._footTot) return;
    let totalMm = 0, totalMin = 0, totalCant = 0;
    for (const r of this.rows) {
      const c = this._calc(r);
      totalMm += c.total;
      totalMin += c.tot;
      totalCant += parseInt(r.cantidad, 10) || 0;
    }
    this._footTot.textContent = totalMm.toLocaleString("es");
    this._footTime.textContent = totalMin.toFixed(1);
    const fc = document.getElementById("cod-foot-cant");
    if (fc) fc.textContent = String(totalCant);
  },

  _aplicarFiltro() {
    const q = (this.filtro || "").trim().toLowerCase();
    for (const { tr, row } of this._trefs || []) {
      const match = !q || (row.codigo || "").toLowerCase().includes(q);
      tr.style.display = match ? "" : "none";
    }
  },
};
