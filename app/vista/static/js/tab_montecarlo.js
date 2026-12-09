/* ==========================================================================
   tab_montecarlo.js — pestaña "Monte Carlo": barrido de camillas con N
   réplicas, capacidad recomendada por metas de servicio (P_sat, Wq, Lq),
   curvas con IC 95 % y la meta marcada, box plot y tabla.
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
      const dias = r.parametros.dias === 1 ? '24 h' : `${r.parametros.dias} días`;
      $('mcStatus').textContent = `${r.replicas} réplicas de ${dias} por capacidad, con las mismas semillas en todas. ` +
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
    const iOpt = r.optimo === null ? -1 : cs.indexOf(r.optimo);
    const k = (e, n) => e.kpis[n];
    const m = r.metas;

    $('mcResults').hidden = false;
    $('optimal').textContent = r.optimo === null
      ? 'Ninguna capacidad probada cumple las metas'
      : `Capacidad recomendada: ${r.optimo} camillas`;
    $('recommendation').textContent = r.recomendacion;

    const conBanda = (n, f = 1) => ({
      x: cs, y: E.map((e) => k(e, n).media * f), puntos: true,
      banda: [E.map((e) => k(e, n).ic_inf * f), E.map((e) => k(e, n).ic_sup * f)],
    });
    const optimo = (n, f = 1) => (iOpt < 0 ? undefined
      : { x: r.optimo, y: k(E[iOpt], n).media * f, etiqueta: 'C*', color: PALETA.coral });
    const meta = (y, texto) => [{ y, color: 'rgba(232,179,90,0.85)', etiqueta: texto }];
    const comunes = { tituloX: 'camillas C', etiquetaX: 'C', formatoX: (x) => x.toFixed(0), xTicks: cs };

    requestAnimationFrame(() => {
      Grafico.lineas($('g-wq'), {
        ...comunes, series: [{ nombre: 'Wq (min)', color: PALETA.turquesa, ...conBanda('wq', 60) }],
        destacado: optimo('wq', 60), lineasH: meta(m.wq_max_min, `meta ${m.wq_max_min} min`), tituloY: 'min', etiquetaY: 'Wq',
      });
      Grafico.lineas($('g-lq'), {
        ...comunes, series: [{ nombre: 'Lq (pacientes)', color: PALETA.azul, ...conBanda('lq') }],
        destacado: optimo('lq'), lineasH: meta(m.lq_max, `meta ${m.lq_max}`), tituloY: 'pacientes', etiquetaY: 'Lq',
      });
      Grafico.lineas($('g-psat'), {
        ...comunes, series: [{ nombre: 'Psat (%)', color: PALETA.violeta, ...conBanda('psat', 100) }],
        destacado: optimo('psat', 100), lineasH: meta(m.psat_max * 100, `meta ${fmt(m.psat_max * 100, 0)} %`), tituloY: '%', etiquetaY: 'Psat %',
      });
      Grafico.cajas($('g-cajas'), {
        cajas: E.map((e) => ({ etiqueta: e.camillas, ...e.caja_wq })), factor: 60, destacar: iOpt,
        tituloX: 'camillas C', tituloY: 'Wq medio por réplica (min)', etiquetaX: 'C =',
      });
    });

    const ic = (s, f, d) => `${fmt(s.media * f, d)} [${fmt(s.ic_inf * f, d)}, ${fmt(s.ic_sup * f, d)}]`;
    $('mcRows').replaceChildren();
    for (const e of E) {
      App.filaTabla($('mcRows'), [
        e.camillas, ic(k(e, 'psat'), 100, 1), ic(k(e, 'wq'), 60, 1), ic(k(e, 'lq'), 1, 2),
        fmt(k(e, 'los').media, 2), fmt(k(e, 'utilizacion').media * 100), e.metas.todas ? 'Sí' : 'No',
      ], e.camillas === r.optimo ? 'optimo' : '');
      $('mcRows').lastElementChild.lastElementChild.className = e.metas.todas ? 'si' : 'no';
    }
  }
})();
