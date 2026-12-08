/* ==========================================================================
   tab_validacion.js — pestaña "Validación LCG": prueba χ² de uniformidad
   (O_i vs E_i) y cada distribución del modelo frente a su curva teórica.
   Responsable: INTEGRANTE 1 (números aleatorios → su vista de validación).
   ========================================================================== */
'use strict';
(() => {
  const ORDEN = ['exponencial', 'triaje', 'erlang', 'poisson', 'gravedad'];

  $('valform').onsubmit = async (ev) => {
    ev.preventDefault();
    if (!$('params').reportValidity()) return;
    $('valRun').disabled = true;
    $('valStatus').textContent = 'Validando…';
    try {
      const p = { ...App.configuracion(), ...App.formData($('valform')) };
      const [a, b] = await Promise.all([App.api('/api/lcg', p), App.api('/api/distribuciones', p)]);
      mostrarChi(a.chi_cuadrado);
      mostrarDistribuciones(b.distribuciones);
      $('valStatus').textContent = 'Validación terminada. No rechazar H₀ no demuestra independencia.';
    } catch (e) {
      $('valStatus').textContent = e.message;
    } finally {
      $('valRun').disabled = false;
    }
  };

  function mostrarChi(q) {
    $('valResults').hidden = false;
    $('chiText').textContent = q.acepta_h0 ? 'No se rechaza la uniformidad (H₀)' : 'Se rechaza la uniformidad (H₀)';
    $('chiDetail').textContent = `χ² = ${fmt(q.chi2_calculado, 3)} · crítico = ${fmt(q.chi2_critico, 3)} · ` +
      `p = ${fmt(q.p_valor, 4)} · α = ${q.alfa} · gl = ${q.grados_libertad}. Línea: frecuencia esperada Eᵢ.`;
    requestAnimationFrame(() => Grafico.barras($('g-chi'), {
      etiquetas: q.limites.slice(0, -1).map((l) => l.toFixed(2)),
      series: [{ nombre: 'Oᵢ observadas', color: PALETA.turquesa, valores: q.observadas }],
      lineas: [{ nombre: 'Eᵢ esperadas', color: PALETA.coral, valores: q.esperadas }],
      tituloX: 'intervalo de U (límite inferior)', tituloY: 'frecuencia', etiquetaX: 'desde',
    }));
  }

  function mostrarDistribuciones(dist) {
    const cont = $('distCharts');
    cont.replaceChildren();
    $('distRows').replaceChildren();
    const claves = ORDEN.filter((k) => dist[k]).concat(Object.keys(dist).filter((k) => !ORDEN.includes(k)));
    for (const clave of claves) {
      const d = dist[clave];
      const tarjeta = document.createElement('div');
      tarjeta.className = 'card';
      tarjeta.innerHTML = `<h3>${d.titulo}</h3><canvas class="grafico"></canvas>`;
      cont.append(tarjeta);
      const canvas = tarjeta.querySelector('canvas');
      requestAnimationFrame(() => Grafico.barras(canvas, {
        etiquetas: d.discreta ? d.centros : d.centros.map((c) => Grafico.fmt(c)),
        series: [{
          nombre: d.discreta ? 'empírica' : 'empírica (densidad)', color: PALETA.turquesa, valores: d.densidad,
          colores: clave === 'gravedad' ? [1, 2, 3, 4, 5].map((g) => PALETA.esi[g]) : undefined,
        }],
        lineas: [{ nombre: d.discreta ? 'teórica' : 'f(x) teórica', color: PALETA.coral, valores: d.teorica }],
        tituloX: d.unidad, tituloY: d.discreta ? 'probabilidad' : 'densidad', anchoBarra: d.discreta ? 0.6 : 0.95,
      }));
      App.filaTabla($('distRows'), [`${d.titulo} (${d.unidad})`, fmt(d.media, 3), fmt(d.media_teorica, 3),
        fmt(d.varianza, 3), fmt(d.varianza_teorica, 3)]);
    }
  }
})();
