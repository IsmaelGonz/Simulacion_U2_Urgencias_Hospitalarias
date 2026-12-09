/* ==========================================================================
   tab_escenarios.js — pestaña "Escenarios": compara vacío, casi lleno y
   lleno con el mismo hospital (N réplicas por escenario). La tabla tiene la
   misma forma que la Tabla 7 del informe: indicadores en filas y escenarios
   en columnas.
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
      const cuerpo = { ...App.configuracion(), ...App.formData($('escform')) };
      const { id } = await App.api('/api/escenarios/comparar', cuerpo);
      const r = await App.esperarTarea(id, (t) => {
        $('escProgress').value = t.progreso;
        $('escStatus').textContent = `Réplicas completadas: ${t.hechas} / ${t.total || '…'}`;
      });
      mostrar(r);
      $('escStatus').textContent = `${r.camillas} camillas, pasillo ${cuerpo.prioridad_por_gravedad ? 'por gravedad' : 'en orden de llegada'}. ` +
        `${r.replicas} réplicas de ${r.dias === 1 ? '24 h' : r.dias + ' días'} por escenario, calculadas en ${fmt(r.segundos, 1)} s.`;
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
    // Tabla 7: indicadores en filas, un escenario por columna
    const tr = document.createElement('tr');
    for (const t of ['Indicador', ...E.map((e) => e.nombre)]) {
      const th = document.createElement('th');
      th.textContent = t;
      tr.append(th);
    }
    $('escHead').replaceChildren(tr);
    const filas = [
      ['Pacientes que llegan', (e) => fmt(k(e, 'llegadas').media, 2)],
      ['Pacientes atendidos', (e) => fmt(k(e, 'atendidos').media, 2)],
      ['Probabilidad de saturación (%)', (e) => fmt(k(e, 'psat').media * 100, 2)],
      ['Espera media en pasillo (min)', (e) => fmt(k(e, 'wq').media * 60, 2)],
      ['Espera media, IC 95% (min)', (e) => `${fmt(k(e, 'wq').ic_inf * 60, 2)} a ${fmt(k(e, 'wq').ic_sup * 60, 2)}`],
      ['Cola media en pasillo (pac.)', (e) => fmt(k(e, 'lq').media, 2)],
      ['Pacientes pendientes al finalizar', (e) => fmt(k(e, 'pendientes_pasillo').media, 2)],
      ['Utilización de camillas (%)', (e) => fmt(k(e, 'utilizacion').media * 100, 2)],
    ];
    $('escRows').replaceChildren();
    for (const [nombre, valor] of filas) App.filaTabla($('escRows'), [nombre, ...E.map(valor)]);
  }

  document.addEventListener('app-lista', () => tarjetas(null));
})();
