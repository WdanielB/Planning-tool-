// Kanban: columnas = procesos (+ Entregado). Cada tarjeta = una orden en su proceso actual.
const Kanban = {
  render(container) {
    container.innerHTML = "";
    const procesos = App.state.procesos; // ordenados
    const ordenes = App.state.ordenes;

    const board = el("div", { class: "kanban" });

    // Una columna por proceso + columna final "Entregado"
    const cols = {};
    for (const p of procesos) {
      const body = el("div", { class: "col-body" });
      cols[p.id] = body;
      board.appendChild(
        el("div", { class: "kanban-col" }, [
          el("h3", {}, [el("span", {}, p.nombre), el("span", { class: "muted col-count", "data-pid": p.id }, "0")]),
          body,
        ])
      );
    }
    const entregadoBody = el("div", { class: "col-body" });
    board.appendChild(
      el("div", { class: "kanban-col" }, [
        el("h3", {}, [el("span", {}, "Entregado"), el("span", { class: "muted col-count", "data-pid": "fin" }, "0")]),
        entregadoBody,
      ])
    );

    const counts = {};
    for (const o of ordenes) {
      const actual = o.procesos.find((p) => p.estado !== "terminado");
      if (!actual) {
        entregadoBody.appendChild(this._card(o, null));
        counts["fin"] = (counts["fin"] || 0) + 1;
      } else {
        (cols[actual.proceso_id] || entregadoBody).appendChild(this._card(o, actual));
        counts[actual.proceso_id] = (counts[actual.proceso_id] || 0) + 1;
      }
    }

    // Placeholder en columnas vacías + conteos
    board.querySelectorAll(".col-body").forEach((b) => {
      if (!b.children.length) b.appendChild(el("div", { class: "empty" }, "—"));
    });
    board.querySelectorAll(".col-count").forEach((c) => {
      c.textContent = counts[c.dataset.pid] || 0;
    });

    container.appendChild(board);
  },

  _card(o, op) {
    const running = op && op.corriendo;
    const card = el("div", { class: "kcard" + (running ? " running" : "") });
    card.appendChild(el("div", { class: "kcode" }, o.codigo_orden));
    card.appendChild(el("div", { class: "kmeta" },
      `${o.modelo_codigo} · cant ${o.cantidad}`));

    if (op) {
      // Tiempos del proceso actual
      const real = running
        ? el("span", { class: "cron-live", "data-base": op.minutos_reales_vivo }, fmtMin(op.minutos_reales_vivo))
        : el("span", {}, fmtMin(op.minutos_reales_vivo));
      card.appendChild(el("div", { class: "ktimes" }, [
        real,
        el("span", { class: "r muted" }, "/ " + fmtMin(op.minutos_estimados) + " est"),
      ]));

      const actions = el("div", { class: "kactions" });
      if (running) {
        actions.appendChild(el("button", {
          class: "btn sm",
          onclick: () => this._do(API.pausarCron(o.id, op.proceso_id)),
        }, "Pausar"));
      } else {
        actions.appendChild(el("button", {
          class: "btn sm primary",
          onclick: () => this._do(API.iniciarCron(o.id, op.proceso_id)),
        }, "Iniciar"));
      }
      actions.appendChild(el("button", {
        class: "btn sm",
        onclick: () => this._do(API.terminarProceso(o.id, op.proceso_id)),
      }, "Terminar →"));

      // Entrada manual de minutos
      const inp = el("input", { type: "number", min: "0", step: "1", value: Math.round(op.minutos_reales_vivo), title: "Minutos reales (manual)" });
      actions.appendChild(inp);
      actions.appendChild(el("button", {
        class: "btn sm",
        onclick: () => this._do(API.setManual(o.id, op.proceso_id, parseFloat(inp.value) || 0)),
      }, "Set"));
      card.appendChild(actions);
    } else {
      card.appendChild(el("div", { class: "ktimes" }, [
        el("span", { class: "pos" }, "Completado " + fmtMin(o.total_real)),
        el("span", { class: "r muted" }, "/ " + fmtMin(o.total_estimado) + " est"),
      ]));
      const r = o.retraso;
      card.appendChild(el("div", { class: "kmeta " + (r > 0 ? "neg" : "pos") },
        "Retraso: " + (r > 0 ? "+" : r < 0 ? "−" : "") + fmtMin(Math.abs(r))));
    }
    return card;
  },

  async _do(promise) {
    try {
      await promise;
      await App.refresh();
    } catch (e) {
      alert("Error: " + e.message);
    }
  },
};
