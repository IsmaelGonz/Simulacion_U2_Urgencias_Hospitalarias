/* ==========================================================================
   tab_montecarlo.js — pestaña "Monte Carlo": barrido de camillas con N
   réplicas, recomendación de costo mínimo, gráficos con IC 95 % y tabla.
   Responsable: INTEGRANTE 3 (Monte Carlo → su vista de resultados).
   ========================================================================== */
'use strict';
(() => {
  $('mcform').onsubmit = async (ev) => {
    ev.preventDefault();
    if (!$('params').reportValidity()) return;
    $('mcRun').disabled = true;
    $('mcResults').hidden = true;
    $('progress').hidden = false;
    $('progress').value = 0;
    try {
      const { id } = await App.api('/api/montecarlo', { ...App.configuracion(), ...App.formData($('mcform')) });
      const r = await App.esperarTarea(id, (t) => {
        $('progress').value = t.progreso;
        $('mcStatus').textContent = `Réplicas completadas: ${t.hechas} / ${t.total || '…'}`;
      });
      mostrar(r);
      $('mcStatus').textContent = `${r.replicas} réplicas de ${r.parametros.dias} días por capacidad, con las mismas semillas en todas. ` +
        `Calculado en ${fmt(r.segundos, 1)} s con ${r.workers} proceso(s).`;
    } catch (e) {
      $('mcStatus').textContent = e.message;
    } finally {
      $('mcRun').disabled = false;
      $('progress').hidden = true;
    }
  };

  function mostrar(r) {
    const E = r.escenarios;
    const cs = E.map((e) => e.camillas);
    const iOpt = cs.indexOf(r.optimo);
    const k = (e, n) => e.kpis[n];

    $('mcResults').hidden = false;
    $('optimal').textContent = `Capacidad de menor costo: ${r.optimo} camillas`;
    $('recommendation').textContent = r.recomendacion;

    const conBanda = (n, f = 1) => ({
      x: cs, y: E.map((e) => k(e, n).media * f), puntos: true,
      banda: [E.map((e) => k(e, n).ic_inf * f), E.map((e) => k(e, n).ic_sup * f)],
    });
    const optimo = (n, f = 1) => ({ x: r.optimo, y: k(E[iOpt], n).media * f, etiqueta: 'C*', color: PALETA.coral });
    const comunes = { tituloX: 'camillas C', etiquetaX: 'C', formatoX: (x) => x.toFixed(0), xTicks: cs };

    requestAnimationFrame(() => {
      Grafico.barras($('g-costo'), {
        etiquetas: cs, destacar: iOpt, apiladas: true, etiquetaX: 'C =',
        series: [
          { nombre: 'camillas', color: PALETA.turquesa, valores: E.map((e) => k(e, 'costo_camillas').media) },
          { nombre: 'pasillo', color: PALETA.ambar, valores: E.map((e) => k(e, 'costo_pasillo').media) },
          { nombre: 'penalización', color: PALETA.coral, valores: E.map((e) => k(e, 'costo_penalizacion').media) },
        ],
        tituloX: 'camillas C', tituloY: '$ / día', formatoY: (v) => (v >= 1000 ? `${Grafico.fmt(v / 1000)}k` : Grafico.fmt(v)),
      });
      Grafico.lineas($('g-wq'), { ...comunes, series: [{ nombre: 'Wq (min)', color: PALETA.turquesa, ...conBanda('wq', 60) }], destacado: optimo('wq', 60), tituloY: 'min', etiquetaY: 'Wq' });
      Grafico.lineas($('g-psat'), { ...comunes, series: [{ nombre: 'Psat (%)', color: PALETA.violeta, ...conBanda('psat', 100) }], destacado: optimo('psat', 100), tituloY: '%', etiquetaY: 'Psat %' });
      Grafico.cajas($('g-cajas'), {
        cajas: E.map((e) => ({ etiqueta: e.camillas, ...e.caja_wq })), factor: 60, destacar: iOpt,
        tituloX: 'camillas C', tituloY: 'Wq medio por réplica (min)', etiquetaX: 'C =',
      });
    });

    $('mcRows').replaceChildren();
    for (const e of E) {
      const wq = k(e, 'wq'), ct = k(e, 'costo_total');
      App.filaTabla($('mcRows'), [
        e.camillas, fmt(k(e, 'psat').media * 100), `${fmt(wq.media * 60)} [${fmt(wq.ic_inf * 60)}, ${fmt(wq.ic_sup * 60)}]`,
        fmt(k(e, 'lq').media, 2), fmt(k(e, 'los').media, 2), fmt(k(e, 'utilizacion').media * 100),
        `${fmt(ct.media, 0)} [${fmt(ct.ic_inf, 0)}, ${fmt(ct.ic_sup, 0)}]`,
      ], e.camillas === r.optimo ? 'optimo' : '');
    }
  }
})();
