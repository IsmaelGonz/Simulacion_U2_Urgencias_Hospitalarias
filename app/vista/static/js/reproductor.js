/* ==========================================================================
   reproductor.js — pestaña "Simulación 3D": pide una corrida al motor DES,
   reproduce su traza de eventos en la escena 3D y muestra indicadores en
   vivo, el monitor S(t)/Q(t) y la espera por gravedad.

   Traza: [t, código, id, extra]
     L llegada · R recepción · Q espera de triaje · T inicio triaje (extra = puesto)
     F fin triaje (extra = gravedad) · P pasillo · C camilla (extra = n°)
     M fase de atención Erlang (extra = fase) · A alta
   Responsable: INTEGRANTE 4 (integración vista ↔ motor).
   ========================================================================== */
'use strict';
(() => {
  const escena = new EscenaUrgencias3D($('canvas'));
  const ETIQUETAS = {
    L: 'Llegada a urgencias', R: 'Recepción / registro', Q: 'Espera de triaje', T: 'Inicio de triaje',
    F: 'Triaje finalizado', P: 'Espera en pasillo: no hay camilla', C: 'Asignación de camilla',
    M: 'Atención médica', A: 'Alta y salida',
  };
  const NOMBRE_ESI = { 1: 'ESI 1 crítico', 2: 'ESI 2', 3: 'ESI 3', 4: 'ESI 4', 5: 'ESI 5' };
  const POR_CARRIL = 5;          // figuras visibles por nivel de gravedad en el pasillo

  let datos = null, traza = [], params = null, idx = 0;
  let personas = new Map(), llegadas = 0, altas = 0, temporizador = null, reproduciendo = false;
  let ultimoMonitor = 0;

  // ------------------------------------------------------------ utilidades
  function nombreFase(n, k) {
    if (k === 3) return ['Evaluación inicial', 'Exámenes y tratamiento', 'Reevaluación'][n - 1];
    if (n === 1) return 'Evaluación inicial';
    if (n === k) return 'Reevaluación';
    return 'Exámenes / tratamiento';
  }

  /** Orden del pasillo: igual que ColaPrioridad del modelo (gravedad, fin de triaje, id). */
  function ordenPasillo(a, b) {
    const porGravedad = params?.prioridad_por_gravedad ? a.gravedad - b.gravedad : 0;
    return porGravedad || a.finTriaje - b.finTriaje || a.id - b.id;
  }

  // ------------------------------------------------------------ aplicar un evento
  function aplicar(e) {
    const [t, codigo, id, extra] = e;
    let p = personas.get(id);
    if (codigo === 'L') {
      for (const [k, v] of personas) if (v.estado === 'alta') personas.delete(k);
      personas.set(id, { id, estado: 'entrada', gravedad: 0, puesto: 0, fase: 0 });
      llegadas++;
      return;
    }
    if (!p) return;
    switch (codigo) {
      case 'R': p.estado = 'recepcion'; break;
      case 'Q': p.estado = 'cola'; break;
      case 'T': p.estado = 'triaje'; p.puesto = extra; break;
      case 'F': p.estado = 'evaluado'; p.gravedad = extra; p.finTriaje = t; break;
      case 'P': p.estado = 'pasillo'; p.estuvoEnPasillo = true; break;
      case 'C': p.estado = 'camilla'; p.puesto = extra; break;
      case 'M': p.fase = extra; break;
      case 'A':
        for (const [k, v] of personas) if (v.estado === 'alta') personas.delete(k);
        p.estado = 'alta'; altas++;
        break;
    }
  }

  // ------------------------------------------------------------ dibujar el estado actual
  function actualizar(instantaneo = false) {
    const e = traza[idx - 1];
    const t = e ? e[0] : 0;
    const B = params?.camillas || Number($('params').camillas.value);
    const E = params?.enfermeras_triaje || 2;
    const todos = [...personas.values()];
    const cola = todos.filter((p) => p.estado === 'cola');
    const pasillo = todos.filter((p) => p.estado === 'pasillo').sort(ordenPasillo);
    const triaje = todos.filter((p) => p.estado === 'triaje');
    const camas = todos.filter((p) => p.estado === 'camilla');
    const prioridad = !!params?.prioridad_por_gravedad;

    // Pasillo: con prioridad, un carril por gravedad; con FIFO, una sola fila.
    const porGravedad = [0, 0, 0, 0, 0];
    pasillo.forEach((p) => porGravedad[p.gravedad - 1]++);
    let visiblesPasillo;
    if (prioridad) {
      const enCarril = [0, 0, 0, 0, 0];
      visiblesPasillo = pasillo
        .map((p) => ({ ...p, orden: enCarril[p.gravedad - 1]++ }))
        .filter((p) => p.orden < POR_CARRIL);
    } else {
      visiblesPasillo = pasillo.slice(0, 27).map((p, i) => ({ ...p, orden: i }));
    }
    const visibles = [
      ...todos.filter((p) => !['cola', 'pasillo'].includes(p.estado)),
      ...cola.slice(0, 18).map((p, i) => ({ ...p, orden: i })),
      ...visiblesPasillo,
    ];
    escena.actualizarSnapshot({
      personas: visibles, activo: e?.[2], puestos: E, num_camillas: B, prioridad,
      camillas_ocupadas: camas.length, triaje_ocupados: triaje.length, cola_triaje: cola.length,
      pasillo_total: pasillo.length, pasillo_por_gravedad: porGravedad, por_carril: POR_CARRIL,
    }, instantaneo);

    // Indicadores en vivo
    const min = Math.floor(t * 60);
    $('clock').textContent = `${String(Math.floor(min / 60) % 24).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
    $('day').textContent = `Día ${Math.floor(min / 1440) + 1}`;
    $('warm').textContent = params && t < params.calentamiento_h ? 'Calentamiento, aún no se mide' : 'Período medido';
    $('beds').textContent = `${camas.length} / ${B}`;
    $('risk').textContent = camas.length === B ? 'Todas ocupadas' : `${B - camas.length} libres`;
    $('beds-bar').style.width = `${(100 * camas.length) / B}%`;
    $('beds-cell').classList.toggle('lleno', camas.length === B);
    $('hall').textContent = pasillo.length;
    $('hall-esi').innerHTML = porGravedad.map((n, i) =>
      `<span class="${n ? '' : 'cero'}" style="--c:${PALETA.esi[i + 1]}" title="${NOMBRE_ESI[i + 1]}">${n}</span>`).join('');
    $('discharge').textContent = altas;
    $('arrivals').textContent = `de ${llegadas} llegadas`;
    $('hall-cell').classList.toggle('esperando', pasillo.length > 0);

    let texto = traza.length ? 'Inicio de la corrida' : 'Elige la demanda y pulsa Simular para ver llegar a los pacientes.';
    if (e) {
      const p = personas.get(e[2]);
      texto = `Paciente ${e[2] + 1}: ${ETIQUETAS[e[1]].toLowerCase()}`;
      if (e[1] === 'F') texto += `, ${NOMBRE_ESI[e[3]]}`;
      if (e[1] === 'C' && p?.estuvoEnPasillo) texto += `, sale del pasillo (${NOMBRE_ESI[p.gravedad]}${prioridad ? ', por prioridad' : ''})`;
      if (e[1] === 'M') texto += `, fase ${e[3]} de ${params.erlang_k}: ${nombreFase(e[3], params.erlang_k).toLowerCase()}`;
    }
    $('event').textContent = texto;
    $('frame').textContent = `Evento ${idx} de ${traza.length}`;
    $('timeline').value = idx;

    const ahora = performance.now();
    if (datos && (instantaneo || ahora - ultimoMonitor > 150)) { ultimoMonitor = ahora; dibujarMonitor(t); }
  }

  // ------------------------------------------------------------ reproducción
  function pausar() { reproduciendo = false; clearTimeout(temporizador); $('play').textContent = 'Reproducir'; }
  function avanzar() {
    if (idx >= traza.length) { pausar(); return false; }
    aplicar(traza[idx++]);
    actualizar();
    return true;
  }
  function paso() {
    if (!reproduciendo) return;
    if (avanzar()) {
      const lento = ['L', 'R', 'T', 'C', 'A', 'P'].includes(traza[idx - 1][1]) ? 700 : 420;
      temporizador = setTimeout(paso, lento / Number($('speed').value));
    }
  }
  function reproducir() {
    if (!traza.length) return;
    if (idx >= traza.length) irA(0);
    reproduciendo = true;
    $('play').textContent = 'Pausar';
    paso();
  }
  function irA(n) {
    pausar();
    personas.clear();
    llegadas = altas = idx = 0;
    while (idx < n && idx < traza.length) aplicar(traza[idx++]);
    actualizar(true);
  }

  $('play').onclick = () => (reproduciendo ? pausar() : reproducir());
  $('step').onclick = () => { pausar(); avanzar(); };
  $('reset').onclick = () => irA(0);
  $('timeline').oninput = (ev) => irA(Number(ev.target.value));
  $('camera').onclick = () => escena.resetCamara();
  document.addEventListener('tab-cambiada', (ev) => { if (ev.detail !== 'sim') pausar(); });

  // ------------------------------------------------------------ gráficos de la corrida
  function dibujarMonitor(t) {
    const serie = datos.animacion.serie;
    let n = 0;
    while (n < serie.length && serie[n][0] <= t) n++;
    const s = serie.slice(0, Math.max(1, n));
    const H = params.dias * 24;
    const paso = H <= 48 ? 4 : 24;
    const zonas = [{ desde: 0, hasta: params.calentamiento_h, color: 'rgba(232,179,90,0.08)' }];
    let ini = null;
    datos.animacion.picos.forEach(([h, pico]) => {
      if (pico && ini === null) ini = h;
      if (!pico && ini !== null) { zonas.push({ desde: ini, hasta: h, color: 'rgba(239,125,111,0.07)' }); ini = null; }
    });
    if (ini !== null) zonas.push({ desde: ini, hasta: H, color: 'rgba(239,125,111,0.07)' });
    Grafico.lineas($('g-monitor'), {
      series: [
        { nombre: 'Camillas ocupadas S(t)', color: PALETA.turquesa, x: s.map((r) => r[0]), y: s.map((r) => r[1]), escalon: true },
        { nombre: 'Pasillo Q(t)', color: PALETA.coral, x: s.map((r) => r[0]), y: s.map((r) => r[2]), escalon: true },
      ],
      xMin: 0, xMax: H,
      xTicks: Array.from({ length: Math.floor((H - 1) / paso) + 1 }, (_, i) => i * paso),
      formatoX: (x) => (paso === 24 ? `D${x / 24 + 1}` : `${String(x % 24).padStart(2, '0')}h`),
      lineasH: [{ y: params.camillas, color: 'rgba(227,233,237,0.4)', etiqueta: `C = ${params.camillas}` }],
      zonas, marcadorX: t, tituloX: 'hora simulada · ámbar: calentamiento · rojizo: noches de vie/sáb',
    });
  }

  function mostrarResultado(r) {
    const items = [
      ['Tiempo saturado', fmt(r.psat * 100) + '%'], ['Espera en pasillo (Wq)', fmt(r.wq * 60) + ' min'],
      ['Pacientes en pasillo (Lq)', fmt(r.lq, 2)], ['Estancia total (LOS)', fmt(r.los, 2) + ' h'], ['Ocupación de camillas', fmt(r.utilizacion * 100) + '%'],
    ];
    $('result').replaceChildren(...items.map(([etiqueta, valor]) => {
      const el = document.createElement('div'), l = document.createElement('small'), v = document.createElement('strong');
      l.textContent = etiqueta; v.textContent = valor; el.append(l, v);
      return el;
    }));
    $('pending').textContent = `Se midieron ${fmt(r.horas_medidas, 0)} h y al cierre quedaban ${r.pendientes_pasillo} pacientes en el pasillo. ` +
      'Wq cuenta a quienes consiguieron camilla; la estancia, a quienes recibieron el alta.';
    const g = [1, 2, 3, 4, 5];
    Grafico.barras($('g-gravedad'), {
      etiquetas: g.map((i) => `ESI ${i} (n=${r.n_por_gravedad[i] || 0})`),
      series: [{
        nombre: 'Wq (min)', color: PALETA.turquesa, colores: g.map((i) => PALETA.esi[i]),
        valores: g.map((i) => (r.wq_por_gravedad[i] || 0) * 60),
      }],
      tituloY: 'minutos', anchoBarra: 0.55,
      tituloX: `n = pacientes que obtuvieron camilla · ${params.prioridad_por_gravedad ? 'con prioridad los graves esperan menos' : 'cola FIFO'}`,
    });
  }

  // ------------------------------------------------------------ ejecutar una corrida
  $('params').onsubmit = async (ev) => {
    ev.preventDefault();
    pausar();
    $('run').disabled = true;
    $('status').textContent = 'Calculando…';
    try {
      datos = await App.api('/api/simular', App.configuracion());
      params = datos.parametros;
      traza = datos.animacion.traza;
      $('timeline').max = traza.length;
      mostrarResultado(datos.resultado);
      irA(0);
      $('status').textContent = params.prioridad_por_gravedad ? 'Corrida lista, pasillo por gravedad' : 'Corrida lista, pasillo en orden de llegada';
      reproducir();
    } catch (e) {
      $('status').textContent = e.message;
    } finally {
      $('run').disabled = false;
    }
  };

  document.addEventListener('app-lista', () => {
    actualizar(true);
    Grafico.vacio($('g-monitor'), 'Inicia una simulación para ver S(t) y Q(t)');
    Grafico.vacio($('g-gravedad'), 'Inicia una simulación');
  });
})();
