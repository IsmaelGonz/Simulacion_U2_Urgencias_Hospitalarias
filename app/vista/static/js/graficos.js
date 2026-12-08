/* ==========================================================================
   graficos.js — mini librería de gráficos en <canvas> (sin dependencias).
   Líneas (con banda IC), barras (agrupadas/apiladas + línea), dispersión
   y diagramas de caja. Incluye tooltip al pasar el mouse.
   Responsable: INTEGRANTE 3 (gráficos estadísticos: IC, box plots, histogramas).
   Se usa en las pestañas de simulación, escenarios, Monte Carlo y validación.
   ========================================================================== */
/* Paleta única de la interfaz, tema oscuro "guardia nocturna".
   Los colores solo comunican algo: verde quirófano = capacidad / sistema,
   ámbar = espera, colores ESI = gravedad de cada paciente.
   La usan los gráficos, las pestañas y la escena 3D (colores de gravedad).
   Los colores de la página están en las variables de estilos.css. */
const PALETA = {
  texto: "#e3e9ed", tenue: "#93a2ae", panel: "#1f262d",
  azul: "#6eaaf2", turquesa: "#5cc2b4", ambar: "#e8b35a", coral: "#ef7d6f",
  verde: "#69cf8f", violeta: "#a991e6", gris: "#8a97a3",
  esi: { 1: "#f2706b", 2: "#f39a58", 3: "#e9cd5f", 4: "#69cf8f", 5: "#6eaaf2" },
  sinTriaje: "#8a97a3",
  fuente: '"Fira Sans", system-ui, -apple-system, "Segoe UI", sans-serif',
};

const Grafico = (() => {
  const TEMA = {
    texto: PALETA.tenue,
    titulo: PALETA.texto,
    rejilla: "rgba(255,255,255,0.06)",
    eje: "rgba(255,255,255,0.18)",
    fuente: `12.5px ${PALETA.fuente}`,
  };
  const PAD = { izq: 58, der: 18, sup: 30, inf: 40 };
  const registro = new Set();
  let tooltip = null;

  // ------------------------------------------------------------- utilidades
  function preparar(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth || 600;
    const h = canvas.clientHeight || 260;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.font = TEMA.fuente;
    return { ctx, w, h, area: { x: PAD.izq, y: PAD.sup, w: w - PAD.izq - PAD.der, h: h - PAD.sup - PAD.inf } };
  }

  function ticks(min, max, n = 5) {
    if (!isFinite(min) || !isFinite(max)) return [0, 1];
    if (min === max) { max = min + 1; }
    const paso0 = (max - min) / n;
    const mag = Math.pow(10, Math.floor(Math.log10(paso0)));
    const r = paso0 / mag;
    const paso = (r < 1.5 ? 1 : r < 3 ? 2 : r < 7 ? 5 : 10) * mag;
    const res = [];
    for (let v = Math.ceil(min / paso) * paso; v <= max + paso * 1e-9; v += paso) res.push(+v.toPrecision(12));
    return res;
  }

  function fmt(v) {
    if (v === null || v === undefined || !isFinite(v)) return "—";
    const a = Math.abs(v);
    if (Number.isInteger(v) && a < 10000) return String(v);
    if (a >= 10000) return Math.round(v).toLocaleString("es-EC");
    if (a >= 100) return v.toFixed(0);
    if (a >= 10) return v.toFixed(1);
    if (a >= 1) return v.toFixed(2);
    if (a === 0) return "0";
    return v.toPrecision(2);
  }

  function rango(valores, incluirCero) {
    let lo = Infinity, hi = -Infinity;
    for (const v of valores) { if (isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } }
    if (!isFinite(lo)) { lo = 0; hi = 1; }
    if (incluirCero) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
    if (lo === hi) { hi = lo + 1; }
    const m = (hi - lo) * 0.06;
    return [incluirCero && lo === 0 ? 0 : lo - m, hi + m];
  }

  function escala(d0, d1, r0, r1) {
    return (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
  }

  function marco(ctx, A, yt, sy, cfg, xEtiquetas) {
    ctx.strokeStyle = TEMA.rejilla; ctx.lineWidth = 1;
    ctx.fillStyle = TEMA.texto; ctx.textAlign = "right"; ctx.textBaseline = "middle";
    for (const t of yt) {
      const y = Math.round(sy(t)) + 0.5;
      if (y < A.y - 1 || y > A.y + A.h + 1) continue;
      ctx.beginPath(); ctx.moveTo(A.x, y); ctx.lineTo(A.x + A.w, y); ctx.stroke();
      ctx.fillText((cfg.formatoY || fmt)(t), A.x - 6, y);
    }
    ctx.strokeStyle = TEMA.eje;
    ctx.beginPath(); ctx.moveTo(A.x + 0.5, A.y); ctx.lineTo(A.x + 0.5, A.y + A.h);
    ctx.lineTo(A.x + A.w, A.y + A.h + 0.5); ctx.stroke();
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    for (const [x, txt] of xEtiquetas) ctx.fillText(txt, x, A.y + A.h + 6);
    if (cfg.tituloX) { ctx.fillStyle = TEMA.texto; ctx.fillText(cfg.tituloX, A.x + A.w / 2, A.y + A.h + 22); }
    if (cfg.tituloY) {
      ctx.save(); ctx.translate(12, A.y + A.h / 2); ctx.rotate(-Math.PI / 2);
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(cfg.tituloY, 0, 0); ctx.restore();
    }
  }

  function leyenda(ctx, A, items) {
    ctx.textBaseline = "middle"; ctx.textAlign = "left";
    let x = A.x + A.w;
    const y = 12;
    for (let i = items.length - 1; i >= 0; i--) {
      const it = items[i];
      const w = ctx.measureText(it.nombre).width;
      x -= w;
      ctx.fillStyle = TEMA.texto; ctx.fillText(it.nombre, x, y);
      x -= 16;
      ctx.fillStyle = it.color;
      if (it.linea) ctx.fillRect(x, y - 1, 12, 2);
      else { ctx.beginPath(); ctx.arc(x + 6, y, 4, 0, 7); ctx.fill(); }
      x -= 14;
    }
  }

  function vacio(canvas, mensaje) {
    const { ctx, w, h } = preparar(canvas);
    ctx.fillStyle = TEMA.texto; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(mensaje || "Sin datos", w / 2, h / 2);
  }

  // ------------------------------------------------------------- tooltip
  function asegurarTooltip(canvas) {
    if (!tooltip) {
      tooltip = document.createElement("div");
      tooltip.className = "tooltip-grafico";
      document.body.appendChild(tooltip);
    }
    if (canvas._conTooltip) return;
    canvas._conTooltip = true;
    canvas.addEventListener("mousemove", (e) => {
      const hits = canvas._hits || [];
      if (!hits.length) return;
      const r = canvas.getBoundingClientRect();
      const mx = e.clientX - r.left, my = e.clientY - r.top;
      let mejor = null, dmin = Infinity;
      for (const h of hits) {
        const d = canvas._soloX ? Math.abs(h.x - mx) : Math.hypot(h.x - mx, h.y - my);
        if (d < dmin) { dmin = d; mejor = h; }
      }
      if (!mejor || dmin > 40) { tooltip.style.display = "none"; return; }
      tooltip.innerHTML = mejor.texto;
      tooltip.style.display = "block";
      tooltip.style.left = `${e.clientX + 14}px`;
      tooltip.style.top = `${e.clientY + 10}px`;
    });
    canvas.addEventListener("mouseleave", () => { tooltip.style.display = "none"; });
  }

  function registrar(canvas, tipo, cfg) {
    canvas._tipo = tipo; canvas._cfg = cfg;
    registro.add(canvas);
    asegurarTooltip(canvas);
  }

  // ------------------------------------------------------------- líneas
  function lineas(canvas, cfg) {
    registrar(canvas, lineas, cfg);
    const series = cfg.series || [];
    if (!series.length || !series.some((s) => s.x.length)) return vacio(canvas, cfg.vacio);
    const { ctx, area: A } = preparar(canvas);
    const xs = series.flatMap((s) => s.x);
    const ys = series.flatMap((s) => [...s.y, ...(s.banda ? [...s.banda[0], ...s.banda[1]] : [])]);
    (cfg.lineasH || []).forEach((l) => ys.push(l.y));
    let [x0, x1] = [cfg.xMin ?? Math.min(...xs), cfg.xMax ?? Math.max(...xs)];
    if (x0 === x1) x1 = x0 + 1;
    let [y0, y1] = rango(ys, cfg.desdeCero !== false);
    if (cfg.yMin !== undefined) y0 = cfg.yMin;
    if (cfg.yMax !== undefined) y1 = cfg.yMax;
    const sx = escala(x0, x1, A.x, A.x + A.w);
    const sy = escala(y0, y1, A.y + A.h, A.y);
    const fx = cfg.formatoX || fmt;
    const xt = cfg.xTicks || ticks(x0, x1, cfg.ticksX || 6);
    marco(ctx, A, ticks(y0, y1), sy, cfg, xt.filter((t) => t >= x0 && t <= x1).map((t) => [sx(t), fx(t)]));

    // zonas sombreadas (p.ej. calentamiento, picos)
    for (const z of cfg.zonas || []) {
      ctx.fillStyle = z.color;
      const a = Math.max(sx(z.desde), A.x), b = Math.min(sx(z.hasta), A.x + A.w);
      if (b > a) ctx.fillRect(a, A.y, b - a, A.h);
    }
    ctx.save();
    ctx.beginPath(); ctx.rect(A.x, A.y - 2, A.w, A.h + 4); ctx.clip();
    for (const l of cfg.lineasH || []) {
      ctx.strokeStyle = l.color; ctx.setLineDash([5, 4]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(A.x, sy(l.y)); ctx.lineTo(A.x + A.w, sy(l.y)); ctx.stroke();
      ctx.setLineDash([]);
      if (l.etiqueta) { ctx.fillStyle = l.color; ctx.textAlign = "left"; ctx.textBaseline = "top"; ctx.fillText(l.etiqueta, A.x + 4, sy(l.y) + 3); }
    }
    const hits = [];
    for (const s of series) {
      if (s.banda) {
        ctx.fillStyle = s.colorBanda || s.color + "33";
        ctx.beginPath();
        s.x.forEach((x, i) => (i ? ctx.lineTo(sx(x), sy(s.banda[1][i])) : ctx.moveTo(sx(x), sy(s.banda[1][i]))));
        for (let i = s.x.length - 1; i >= 0; i--) ctx.lineTo(sx(s.x[i]), sy(s.banda[0][i]));
        ctx.closePath(); ctx.fill();
      }
      ctx.strokeStyle = s.color; ctx.lineWidth = s.ancho || 2;
      if (s.discontinua) ctx.setLineDash([6, 4]);
      ctx.beginPath();
      let prevY = null;
      s.x.forEach((x, i) => {
        const X = sx(x), Y = sy(s.y[i]);
        if (i === 0) ctx.moveTo(X, Y);
        else if (s.escalon) { ctx.lineTo(X, prevY); ctx.lineTo(X, Y); }
        else ctx.lineTo(X, Y);
        prevY = Y;
      });
      ctx.stroke(); ctx.setLineDash([]);
      if (s.puntos) {
        ctx.fillStyle = s.color;
        s.x.forEach((x, i) => { ctx.beginPath(); ctx.arc(sx(x), sy(s.y[i]), 3, 0, 7); ctx.fill(); });
      }
      if (!s.sinTooltip && s.x.length < 400) {
        s.x.forEach((x, i) => hits.push({
          x: sx(x), y: sy(s.y[i]),
          texto: `<b>${s.nombre}</b><br>${cfg.etiquetaX || "x"}: ${fx(x)}<br>${cfg.etiquetaY || "y"}: ${fmt(s.y[i])}` +
            (s.banda ? `<br>IC95%: [${fmt(s.banda[0][i])}; ${fmt(s.banda[1][i])}]` : ""),
        }));
      }
    }
    if (cfg.destacado) {
      const d = cfg.destacado;
      ctx.strokeStyle = d.color || PALETA.texto; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(sx(d.x), sy(d.y), 7, 0, 7); ctx.stroke();
      if (d.etiqueta) { ctx.fillStyle = d.color || PALETA.texto;
        ctx.textAlign = sx(d.x) > A.x + A.w - 20 ? "right" : sx(d.x) < A.x + 20 ? "left" : "center"; ctx.textBaseline = "bottom"; ctx.fillText(d.etiqueta, sx(d.x), sy(d.y) - 10); }
    }
    if (cfg.marcadorX !== undefined && cfg.marcadorX !== null) {
      const X = sx(cfg.marcadorX);
      ctx.strokeStyle = "rgba(227,233,237,0.55)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(X, A.y); ctx.lineTo(X, A.y + A.h); ctx.stroke();
    }
    ctx.restore();
    leyenda(ctx, A, series.filter((s) => s.nombre && !s.sinLeyenda).map((s) => ({ nombre: s.nombre, color: s.color, linea: true })));
    canvas._hits = hits; canvas._soloX = false;
  }

  // ------------------------------------------------------------- barras
  function barras(canvas, cfg) {
    registrar(canvas, barras, cfg);
    const et = cfg.etiquetas || [];
    if (!et.length) return vacio(canvas, cfg.vacio);
    const { ctx, area: A } = preparar(canvas);
    const series = cfg.series || [];
    const lin = cfg.lineas || [];
    let valores = [];
    if (cfg.apiladas) valores = et.map((_, i) => series.reduce((s, se) => s + (se.valores[i] || 0), 0));
    else valores = series.flatMap((s) => [...s.valores, ...(s.errores || []).map((e) => e[1])]);
    lin.forEach((l) => (valores = valores.concat(l.valores)));
    let [y0, y1] = rango(valores, true);
    if (cfg.yMax !== undefined) y1 = cfg.yMax;
    const sy = escala(y0, y1, A.y + A.h, A.y);
    const banda = A.w / et.length;
    const cada = Math.max(1, Math.ceil(et.length / Math.floor(A.w / 46)));
    marco(ctx, A, ticks(y0, y1), sy, cfg,
      et.map((e, i) => [A.x + banda * (i + 0.5), i % cada === 0 ? String(e) : ""]));
    const hits = [];
    const anchoGrupo = banda * (cfg.anchoBarra || 0.72);
    et.forEach((e, i) => {
      const cx = A.x + banda * (i + 0.5);
      if (cfg.destacar === i) {
        ctx.fillStyle = "rgba(92,194,180,0.09)";
        ctx.fillRect(cx - banda / 2, A.y, banda, A.h);
      }
      let base = 0;
      const n = cfg.apiladas ? 1 : series.length;
      series.forEach((s, j) => {
        const v = s.valores[i] || 0;
        const w = anchoGrupo / n;
        const x = cfg.apiladas ? cx - anchoGrupo / 2 : cx - anchoGrupo / 2 + j * w;
        const yA = sy(cfg.apiladas ? base + v : v), yB = sy(cfg.apiladas ? base : 0);
        ctx.fillStyle = (s.colores && s.colores[i]) || s.color;
        const bw = Math.max(1, w - (n > 1 ? 2 : 0)), bh = Math.max(0, yB - yA);
        if (!cfg.apiladas && ctx.roundRect && bh > 0) {
          ctx.beginPath(); ctx.roundRect(x, yA, bw, bh, [Math.min(4, bw / 2), Math.min(4, bw / 2), 0, 0]); ctx.fill();
        } else ctx.fillRect(x, yA, bw, bh);
        if (s.errores && s.errores[i]) {                 // barra de error (IC 95 %)
          const [lo, hi] = s.errores[i], mx = x + bw / 2, cap = Math.min(10, bw / 4);
          ctx.strokeStyle = PALETA.texto; ctx.lineWidth = 1.5; ctx.beginPath();
          ctx.moveTo(mx, sy(lo)); ctx.lineTo(mx, sy(hi));
          ctx.moveTo(mx - cap, sy(lo)); ctx.lineTo(mx + cap, sy(lo));
          ctx.moveTo(mx - cap, sy(hi)); ctx.lineTo(mx + cap, sy(hi)); ctx.stroke();
        }
        if (cfg.apiladas) base += v;
      });
      const partes = series.map((s) => `${s.nombre || ""}: ${fmt(s.valores[i])}` +
        (s.errores && s.errores[i] ? ` (IC95%: ${fmt(s.errores[i][0])} – ${fmt(s.errores[i][1])})` : ""));
      if (cfg.apiladas) partes.push(`<b>Total: ${fmt(base)}</b>`);
      lin.forEach((l) => partes.push(`${l.nombre}: ${fmt(l.valores[i])}`));
      hits.push({ x: cx, y: A.y + A.h / 2, texto: `<b>${cfg.etiquetaX || ""} ${e}</b><br>${partes.join("<br>")}` });
    });
    for (const l of lin) {
      ctx.strokeStyle = l.color; ctx.lineWidth = 2; ctx.fillStyle = l.color;
      ctx.beginPath();
      l.valores.forEach((v, i) => { const X = A.x + banda * (i + 0.5); i ? ctx.lineTo(X, sy(v)) : ctx.moveTo(X, sy(v)); });
      ctx.stroke();
      l.valores.forEach((v, i) => { ctx.beginPath(); ctx.arc(A.x + banda * (i + 0.5), sy(v), 2.6, 0, 7); ctx.fill(); });
    }
    leyenda(ctx, A, [...series.filter((s) => !s.colores).map((s) => ({ nombre: s.nombre, color: s.color })),
      ...lin.map((l) => ({ nombre: l.nombre, color: l.color, linea: true }))].filter((i) => i.nombre));
    canvas._hits = hits; canvas._soloX = true;
  }

  // ------------------------------------------------------------- dispersión
  function dispersion(canvas, cfg) {
    registrar(canvas, dispersion, cfg);
    const pts = cfg.puntos || [];
    if (!pts.length) return vacio(canvas, cfg.vacio);
    const { ctx, area: A } = preparar(canvas);
    const sx = escala(cfg.xMin ?? 0, cfg.xMax ?? 1, A.x, A.x + A.w);
    const sy = escala(cfg.yMin ?? 0, cfg.yMax ?? 1, A.y + A.h, A.y);
    marco(ctx, A, ticks(cfg.yMin ?? 0, cfg.yMax ?? 1), sy, cfg,
      ticks(cfg.xMin ?? 0, cfg.xMax ?? 1).map((t) => [sx(t), fmt(t)]));
    ctx.fillStyle = cfg.color || PALETA.azul;
    for (const [x, y] of pts) ctx.fillRect(sx(x) - 1, sy(y) - 1, 2, 2);
    canvas._hits = [];
  }

  // ------------------------------------------------------------- cajas
  function cajas(canvas, cfg) {
    registrar(canvas, cajas, cfg);
    const cs = cfg.cajas || [];
    if (!cs.length) return vacio(canvas, cfg.vacio);
    const { ctx, area: A } = preparar(canvas);
    const f = cfg.factor || 1;
    const todos = cs.flatMap((c) => [c.min * f, c.max * f]);
    const [y0, y1] = rango(todos, true);
    const sy = escala(y0, y1, A.y + A.h, A.y);
    const banda = A.w / cs.length;
    marco(ctx, A, ticks(y0, y1), sy, cfg, cs.map((c, i) => [A.x + banda * (i + 0.5), String(c.etiqueta)]));
    const hits = [];
    cs.forEach((c, i) => {
      const cx = A.x + banda * (i + 0.5), w = Math.min(34, banda * 0.55);
      const col = (cfg.colores && cfg.colores[i]) || (cfg.destacar === i ? PALETA.coral : (cfg.color || PALETA.turquesa));
      ctx.strokeStyle = col; ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(cx, sy(c.bigote_inf * f)); ctx.lineTo(cx, sy(c.q1 * f));
      ctx.moveTo(cx, sy(c.q3 * f)); ctx.lineTo(cx, sy(c.bigote_sup * f));
      ctx.moveTo(cx - w / 4, sy(c.bigote_inf * f)); ctx.lineTo(cx + w / 4, sy(c.bigote_inf * f));
      ctx.moveTo(cx - w / 4, sy(c.bigote_sup * f)); ctx.lineTo(cx + w / 4, sy(c.bigote_sup * f));
      ctx.stroke();
      ctx.fillStyle = col + "33";
      ctx.fillRect(cx - w / 2, sy(c.q3 * f), w, sy(c.q1 * f) - sy(c.q3 * f));
      ctx.strokeRect(cx - w / 2, sy(c.q3 * f), w, sy(c.q1 * f) - sy(c.q3 * f));
      ctx.lineWidth = 2.4; ctx.beginPath();
      ctx.moveTo(cx - w / 2, sy(c.mediana * f)); ctx.lineTo(cx + w / 2, sy(c.mediana * f)); ctx.stroke();
      ctx.fillStyle = col;
      for (const o of c.atipicos || []) { ctx.beginPath(); ctx.arc(cx, sy(o * f), 2.4, 0, 7); ctx.fill(); }
      hits.push({ x: cx, y: sy(c.mediana * f), texto:
        `<b>${cfg.etiquetaX || ""} ${c.etiqueta}</b><br>máx: ${fmt(c.max * f)}<br>Q3: ${fmt(c.q3 * f)}<br>mediana: ${fmt(c.mediana * f)}<br>Q1: ${fmt(c.q1 * f)}<br>mín: ${fmt(c.min * f)}<br>atípicos: ${(c.atipicos || []).length}` });
    });
    canvas._hits = hits; canvas._soloX = true;
  }

  function redibujarTodos() {
    for (const c of registro) if (c.isConnected && c.offsetParent !== null && c._tipo) c._tipo(c, c._cfg);
  }
  let espera = null;
  window.addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(redibujarTodos, 120); });

  return { lineas, barras, dispersion, cajas, redibujarTodos, fmt, vacio };
})();
