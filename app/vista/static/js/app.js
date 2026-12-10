/* ==========================================================================
   app.js — núcleo de la interfaz: utilidades, llamadas a la API, pestañas
   y lectura de la configuración del hospital.

   Eventos que emite:
     "app-lista"      cuando llegan los valores por defecto del servidor
     "tab-cambiada"   detail = id de la pestaña mostrada
   Responsable: INTEGRANTE 4 (controlador / integración).
   ========================================================================== */
'use strict';

const $ = (id) => document.getElementById(id);
const fmt = (n, d = 1) => Number(n).toFixed(d);

const App = {
  defectos: {},
  escenarios: [],

  /** Lee un formulario: números como Number, "true"/"false" como booleanos, el resto como texto. */
  formData(form) {
    const datos = {};
    for (const [k, v] of new FormData(form)) {
      if (v === 'true' || v === 'false') datos[k] = v === 'true';
      else if (v !== '' && !Number.isNaN(Number(v))) datos[k] = Number(v);
      else datos[k] = v;
    }
    return datos;
  },

  /** GET si no hay datos, POST con JSON si los hay. Lanza Error con los mensajes del servidor. */
  async api(ruta, datos) {
    const r = await fetch(ruta, datos === undefined ? {} : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(datos),
    });
    const j = await r.json();
    if (!r.ok || j.ok === false) throw new Error((j.errores || ['Error de servidor']).join('; '));
    return j;
  },

  /** Configuración del hospital (pestaña Simulación 3D) + demanda del escenario elegido. */
  configuracion() {
    const e = App.escenarios.find((x) => x.clave === $('escenario').value);
    return {
      ...App.formData($('params')),
      ...(e ? { tasas_horarias: e.tasas_horarias, factor_fin_semana: e.factor_fin_semana, dia_inicio: e.dia_inicio } : {}),
    };
  },

  /** Consulta una tarea en segundo plano hasta que termina. */
  async esperarTarea(id, alProgresar) {
    for (;;) {
      const t = await App.api('/api/tareas/' + id);
      if (alProgresar) alProgresar(t);
      if (t.estado === 'error') throw new Error(t.error);
      if (t.estado === 'terminada') return t.resultado;
      await new Promise((r) => setTimeout(r, 400));
    }
  },

  filaTabla(tbody, valores, clase = '') {
    const tr = document.createElement('tr');
    tr.className = clase;
    for (const v of valores) {
      const td = document.createElement('td');
      td.textContent = v;
      tr.append(td);
    }
    tbody.append(tr);
  },

  mostrarPestana(id) {
    document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x.dataset.tab === id));
    document.querySelectorAll('.panel-tab').forEach((x) => (x.hidden = x.id !== id));
    requestAnimationFrame(() => {
      Grafico.redibujarTodos();
      document.dispatchEvent(new CustomEvent('tab-cambiada', { detail: id }));
    });
  },
};

// ------------------------------------------------------------- pestañas
for (const b of document.querySelectorAll('.tab')) b.onclick = () => App.mostrarPestana(b.dataset.tab);

// ------------------------------------------------------------- triaje: triangular / exponencial
function actualizarTriaje() {
  const tri = $('triaje-modelo').value === 'triangular';
  $('triaje-tri').hidden = !tri;
  $('triaje-exp').hidden = tri;
}
$('triaje-modelo').onchange = actualizarTriaje;
actualizarTriaje();

// ------------------------------------------------------------- arranque
window.addEventListener('DOMContentLoaded', async () => {
  try {
    App.defectos = await App.api('/api/parametros');
    App.escenarios = App.defectos.escenarios;
    document.dispatchEvent(new CustomEvent('app-lista'));
  } catch (e) {
    $('status').textContent = e.message;
  }
});
