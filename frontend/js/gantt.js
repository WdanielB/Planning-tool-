// Gantt: procesos por baranda en una línea de tiempo (eje en horas).
// Cada orden = una fila; sus 5 procesos van encadenados en secuencia.
// Duración: tiempo real si el proceso lo tiene; si no, el estimado.
const Gantt = {
  HORA_PX: 80, // ancho de una hora en píxeles

  // colores por orden de proceso (1..5)
  COLORES: {
    1: "#2d6a7a", // cortado
    2: "#6a5a8a",
    3: "#8a6a2d",
    4: "#3a7d6a",
    5: "#9a4a5a",
  },

  render(container) {
    container.innerHTML = "";
    const ordenes = App.state.ordenes;
    const procesos = App.state.procesos;

    if (!ordenes.length) {
      container.appendChild(el("div", { class: "card" }, [
        el("div", { class: "card-body" }, [
          el("div", { class: "empty" }, "No hay órdenes que mostrar. Crea órdenes en Base de datos."),
        ]),
      ]));
      return;
    }

    // 1) calcular inicio (offset) y segmentos de cada orden
    const parse = (s) => {
      // "YYYY-MM-DD HH:MM:SS" -> Date (tratado como local para el eje relativo)
      if (!s) return new Date();
      const [d, t] = s.split(" ");
      const [Y, M, D] = d.split("-").map(Number);
      const [h, m, sec] = (t || "0:0:0").split(":").map(Number);
      return new Date(Y, M - 1, D, h || 0, m || 0, sec || 0);
    };

    const filas = ordenes.map((o) => {
      const inicio = parse(o.creado_en);
      let cursor = 0; // minutos desde el inicio de la orden
      const segs = o.procesos.map((p) => {
        const dur = p.minutos_reales_vivo > 0 ? p.minutos_reales_vivo : p.minutos_estimados;
        const seg = { p, ini: cursor, dur: Math.max(dur, 0) };
        cursor += seg.dur;
        return seg;
      });
      return { o, inicioMs: inicio.getTime(), totalMin: cursor, segs };
    });

    const t0 = Math.min(...filas.map((f) => f.inicioMs));
    for (const f of filas) f.offsetMin = (f.inicioMs - t0) / 60000;
    const totalMin = Math.max(...filas.map((f) => f.offsetMin + f.totalMin), 60);
    const totalHoras = Math.ceil(totalMin / 60);
    const pxMin = this.HORA_PX / 60;
    const anchoTrack = totalMin * pxMin;

    // 2) construir tabla Gantt
    const card = el("div", { class: "card" }, [
      el("h2", {}, [
        el("span", {}, `Gantt de procesos · ${ordenes.length} ${ordenes.length === 1 ? "orden" : "órdenes"}`),
        el("span", { class: "muted", style: "font-weight:400" }, `inicio ${this._fechaCorta(new Date(t0))}`),
      ]),
    ]);
    const body = el("div", { class: "card-body" });

    body.appendChild(this._leyenda(procesos));

    const scroll = el("div", { class: "gantt-scroll" });
    const grid = el("div", { class: "gantt", style: `--track:${anchoTrack}px` });

    // encabezado de horas
    const header = el("div", { class: "gantt-row gantt-header" });
    header.appendChild(el("div", { class: "gantt-label" }, "Orden"));
    const headTrack = el("div", { class: "gantt-track" });
    for (let h = 0; h <= totalHoras; h++) {
      headTrack.appendChild(el("div", {
        class: "gantt-tick",
        style: `left:${h * this.HORA_PX}px`,
      }, `${h}h`));
    }
    header.appendChild(headTrack);
    grid.appendChild(header);

    // filas
    for (const f of filas) {
      const row = el("div", { class: "gantt-row" });
      row.appendChild(el("div", { class: "gantt-label", title: `${f.o.modelo_codigo} · ${f.o.modelo_nombre || ""}` }, [
        el("span", { class: "kcode" }, f.o.codigo_orden),
        el("span", { class: "muted", style: "font-size:11px" }, ` ${fmtMin(f.totalMin)}`),
      ]));
      const track = el("div", { class: "gantt-track" });
      // líneas de hora de fondo
      for (let h = 0; h <= totalHoras; h++) {
        track.appendChild(el("div", { class: "gantt-vline", style: `left:${h * this.HORA_PX}px` }));
      }
      for (const s of f.segs) {
        if (s.dur <= 0) continue;
        const left = (f.offsetMin + s.ini) * pxMin;
        const width = Math.max(s.dur * pxMin, 3);
        const bar = el("div", {
          class: `gantt-bar estado-${s.p.estado}`,
          style: `left:${left}px;width:${width}px;background:${this.COLORES[s.p.proceso_orden] || "#888"}`,
          title: `${s.p.proceso} · ${s.p.estado} · ${fmtMin(s.dur)}` +
                 (s.p.minutos_reales_vivo > 0 ? ` (real)` : ` (est.)`),
        }, width > 34 ? el("span", { class: "gantt-bar-txt" }, s.p.proceso.slice(0, Math.floor(width / 7))) : null);
        track.appendChild(bar);
      }
      row.appendChild(track);
      grid.appendChild(row);
    }

    scroll.appendChild(grid);
    body.appendChild(scroll);
    card.appendChild(body);
    container.appendChild(card);
  },

  _leyenda(procesos) {
    const wrap = el("div", { class: "gantt-leyenda" });
    for (const p of procesos) {
      wrap.appendChild(el("span", { class: "gl-item" }, [
        el("span", { class: "gl-color", style: `background:${this.COLORES[p.orden] || "#888"}` }),
        p.nombre,
      ]));
    }
    wrap.appendChild(el("span", { class: "gl-item muted", style: "margin-left:12px" }, [
      el("span", { class: "gl-color", style: "background:#999;opacity:.4" }),
      "pendiente (más claro)",
    ]));
    return wrap;
  },

  _fechaCorta(d) {
    const p = (n) => String(n).padStart(2, "0");
    return `${p(d.getDate())}/${p(d.getMonth() + 1)} ${p(d.getHours())}:${p(d.getMinutes())}`;
  },
};
