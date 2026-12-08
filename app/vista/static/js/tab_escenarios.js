/* ==========================================================================
   tab_escenarios.js — pestaña "Escenarios": compara vacío, casi lleno y
   lleno con el mismo hospital (N réplicas por escenario).
   Responsable: INTEGRANTE 1.
   ========================================================================== */
'use strict';
(() => {
  const COLOR = { vacio: PALETA.verde, medio: PALETA.ambar, lleno: PALETA.coral };
  const corto = (e) => e.nombre.split(' · ')[0];

  function tarjetas(resultados) {
    $('escCards').innerHTML = App.escenarios.map((e) => {
      const r = resultados && resultados.find((x) => x.clave === e.clave);
      const k = r && r.kpis;
      const v = (f) => (k ? f(k) : '—');
      return `<div class="esc-card" style="--c:${COLOR[e.clave]}">
        <h3>${e.nombre}</h3>
        <p>${e.descripcion}</p>
        <div class="grande"><small>Ocupación de camillas</small><strong>${v((k) => fmt(k.utilizacion.media * 100) + '%')}</strong>
          <div class="medidor"><div style="width:${k ? Math.min(100, k.utilizacion.media * 100) : 0}%"></div></div></div>
        <dl>
          <div><dt>Pacientes / día</dt><dd>${Math.round(e.pacientes_dia)}</dd></div>
          <div><dt>Tiempo saturado</dt><dd>${v((k) => fmt(k.psat.media * 100) + '%')}</dd></div>
          <div><dt>Espera en pasillo</dt><dd>${v((k) => fmt(k.wq.media * 60) + ' min')}</dd></div>
          <div><dt>Esperaron camilla</dt><dd>${v((k) => fmt(k.prob_esperar.media * 100) + '%')}</dd></div>
        </dl>
        <button data-ver="${e.clave}">Ver en la sala</button>
      </div>`;
    }).join('');
  }

  $('escCards').addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-ver]');
    if (!b) return;
    $('escenario').value = b.dataset.ver;
    App.mostrarPestana('sim');
    $('params').requestSubmit();
  });

  $('escform').onsubmit = async (ev) => {
    ev.preventDefault();
    if (!$('params').reportValidity()) return;
    $('escRun').disabled = true;
    $('escProgress').hidden = false;
    try {
      const costos = App.formData($('mcform'));
      const cuerpo = {
        ...App.configuracion(), ...App.formData($('escform')),
        costo_camilla_dia: costos.costo_camilla_dia, costo_pasillo_hora: costos.costo_pasillo_hora,
        costo_penalizacion_dia: costos.costo_penalizacion_dia,
      };
      const { id } = await App.api('/api/escenarios/comparar', cuerpo);
      const r = await App.esperarTarea(id, (t) => {
        $('escProgress').value = t.progreso;
        $('escStatus').textContent = `Réplicas completadas: ${t.hechas} / ${t.total || '…'}`;
      });
      mostrar(r);
      $('escStatus').textContent = `${r.camillas} camillas, pasillo ${cuerpo.prioridad_por_gravedad ? 'por gravedad' : 'en orden de llegada'}. ` +
        `${r.replicas} réplicas de ${r.dias} días por escenario, calculadas en ${fmt(r.segundos, 1)} s.`;
    } catch (e) {
      $('escStatus').textContent = e.message;
    } finally {
      $('escRun').disabled = false;
      $('escProgress').hidden = true;
    }
  };

  function mostrar(r) {
    const E = r.escenarios;
    const nombres = E.map(corto);
    const k = (e, n) => e.kpis[n];
    tarjetas(E);
    $('escResults').hidden = false;
    requestAnimationFrame(() => {
      Grafico.barras($('g-esc-porc'), {
        etiquetas: nombres,
        series: [
          { nombre: 'Ocupación', color: PALETA.turquesa, valores: E.map((e) => k(e, 'utilizacion').media * 100) },
          { nombre: 'Tiempo saturado', color: PALETA.coral, valores: E.map((e) => k(e, 'psat').media * 100) },
          { nombre: 'Esperaron camilla', color: PALETA.ambar, valores: E.map((e) => k(e, 'prob_esperar').media * 100) },
        ],
        yMax: 100, tituloY: '%',
      });
      Grafico.barras($('g-esc-wq'), {
        etiquetas: nombres,
        series: [{
          nombre: 'Wq (min)', color: PALETA.turquesa, colores: E.map((e) => COLOR[e.clave]),
          valores: E.map((e) => k(e, 'wq').media * 60),
          errores: E.map((e) => [k(e, 'wq').ic_inf * 60, k(e, 'wq').ic_sup * 60]),
        }],
        tituloY: 'minutos', anchoBarra: 0.45,
      });
      Grafico.barras($('g-esc-grav'), {
        etiquetas: [1, 2, 3, 4, 5].map((g) => `ESI ${g}`),
        series: E.map((e, i) => ({
          nombre: nombres[i], color: COLOR[e.clave],
          valores: [1, 2, 3, 4, 5].map((g) => (e.wq_por_gravedad[g] || 0) * 60),
        })),
        tituloY: 'minutos', tituloX: 'nivel de gravedad',
      });
    });
    $('escRows').replaceChildren();
    for (const e of E) {
      const wq = k(e, 'wq');
      App.filaTabla($('escRows'), [
        e.nombre, Math.round(e.pacientes_dia), fmt(k(e, 'utilizacion').media * 100), fmt(k(e, 'psat').media * 100),
        `${fmt(wq.media * 60)} [${fmt(wq.ic_inf * 60)}, ${fmt(wq.ic_sup * 60)}]`, fmt(k(e, 'lq').media, 2),
        fmt(k(e, 'los').media, 2), fmt(k(e, 'costo_total').media, 0),
      ]);
    }
  }

  document.addEventListener('app-lista', () => tarjetas(null));
})();
