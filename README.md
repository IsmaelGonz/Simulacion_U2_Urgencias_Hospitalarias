# Urgencias hospitalarias · Simulador unificado 3D

Simulación de eventos discretos (DES) y Monte Carlo para estimar la saturación de una sala de urgencias y decidir cuántas camillas de observación contratar. Une la vista **3D isométrica** con los **gráficos estadísticos** del simulador 2D. La animación, los indicadores y Monte Carlo usan el mismo motor en Python.

Universidad Nacional de Loja · Ingeniería en Computación · Simulación — Objetivo 04.

---

## 1. Ejecutar

Requiere **Python 3.10 o superior**. No necesita Flask, Node.js ni internet: el servidor es el de la librería estándar de Python y los gráficos están hechos con `<canvas>`.

La interfaz usa un tema oscuro ("guardia nocturna"): la sala 3D es una maqueta iluminada sobre un piso oscuro y los colores solo comunican algo (verde quirófano = capacidad, ámbar = espera, colores ESI = gravedad). Las fuentes Fira Sans y Bitter (licencia OFL) van incluidas en `app/vista/static/fonts`, así que también funciona sin internet. Los colores se cambian en `estilos.css` (página), `PALETA` en `graficos.js` (gráficos) y `T` en `escena_3d.js` (sala 3D).

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

python -m pip install -r requirements.txt
python run.py                 # abre http://127.0.0.1:5000
python run.py --port 8000     # otro puerto
python -m pytest -q           # pruebas
python experimento_consola.py # Monte Carlo 365 días x 100 réplicas → CSV
```

> No subas la carpeta `.venv` ni `.idea` a GitHub (ya están en `.gitignore`).

---

## 2. Pantallas

| Pestaña | Qué muestra |
|---|---|
| **Simulación 3D** | Hospital en 3D (girar con el mouse, zoom con la rueda): entrada → recepción → espera de triaje → triaje → **pasillo con prioridad** → camillas (k fases Erlang) → alta. Indicadores en vivo, pacientes en pasillo por gravedad, línea de tiempo de eventos, 5 KPIs de la corrida y dos gráficos: **S(t) y Q(t) en el tiempo** (sincronizado con la reproducción) y **espera en pasillo por gravedad**. |
| **Escenarios** | Vacío, casi lleno y lleno con el mismo hospital: tarjetas con ocupación, gráfico de **ocupación y saturación**, **W<sub>q</sub> con IC 95 %**, **espera por gravedad en cada escenario** y tabla. Botón "Ver en 3D" en cada tarjeta. |
| **Monte Carlo** | Barrido de camillas (por defecto C = 14…24, 100 réplicas de 24 h): capacidad recomendada por **metas de servicio**, curvas de **W<sub>q</sub>(C)**, **L<sub>q</sub>(C)** y **P<sub>sat</sub>(C)** con IC 95 % y la meta marcada, **box plot de W<sub>q</sub>** y tabla con intervalos. |
| **Validación LCG** | Prueba χ² (O<sub>i</sub> vs E<sub>i</sub>), histogramas de cada distribución frente a su curva teórica (exponencial, triangular, Erlang, Poisson, gravedad) y tabla de momentos. |

---

## 3. Cola con prioridad en el pasillo

- Por defecto el pasillo es una **cola con prioridad por gravedad ESI 1–5**: al liberarse una camilla entra el paciente más grave; a igual gravedad, el que terminó triaje primero (`ColaPrioridad` en `app/modelo/simulacion/colas.py`).
- En la vista 3D el pasillo se dibuja como **5 carriles**, uno por nivel de gravedad. Cada carril muestra hasta 5 figuras y, si hay más, una etiqueta `ESI n +k`. El primero de cada carril está junto a las camillas.
- La espera por gravedad (pestañas Simulación y Escenarios) muestra el efecto: ESI 1 y 2 casi no esperan y ESI 4–5 absorben la espera.
- Se puede cambiar a **FIFO** en "Cola de pasillo" para comparar. Las pruebas `test_pasillo_respeta_prioridad_por_gravedad` y `test_prioridad_reduce_espera_de_los_graves` lo verifican.

---

## 4. Modelo

- **LCG propio** (a = 1664525, c = 1013904223, m = 2³²) validado con χ² (α = 0,05).
- **Llegadas** Poisson no homogéneo λ(t) por adelgazamiento; los tiempos entre llegadas son exponenciales por transformada inversa. Picos en noches de viernes y sábado.
- **Triaje** Triangular(3, 7, 15) min por **transformada inversa por tramos** (protocolo, paso 03). Opción Exponencial(μ = 7,2/h, Fórmula 4 del informe) en "Parámetros del modelo".
- **Atención** Erlang(k = 3, μ = 1,5/h) por convolución: k fases exponenciales (evaluación, exámenes/tratamiento, reevaluación).
- **Horizonte**: días totales por réplica con calentamiento incluido (por defecto 1 día y 4 h de warm-up en la animación; 7 días en Escenarios y Monte Carlo).
- **KPIs**: P<sub>sat</sub> (tiempo con todas las camillas ocupadas), W<sub>q</sub>, L<sub>q</sub> (promedio temporal), LOS, ocupación. W<sub>q</sub> se mide en quienes consiguieron camilla; los que siguen en pasillo al cierre se reportan como pendientes.
- **Capacidad óptima (objetivo general)**: equilibrar la espera y la sobreocupación del pasillo, sin costos monetarios. C\* es la **menor** cantidad de camillas cuyo promedio de réplicas cumple las tres metas: P<sub>sat</sub> ≤ 10 %, W<sub>q</sub> ≤ 5 min y L<sub>q</sub> ≤ 0,5 pacientes (editables). Con el escenario base resulta **C\* = 21**. Si ninguna capacidad cumple, la recomendación pide ampliar C máx.
- Monte Carlo usa las **mismas semillas** en todas las capacidades (números aleatorios comunes) y varios procesos si el equipo tiene más de 2 núcleos.

Datos sintéticos y editables; no representan un hospital real.

---

## 5. Arquitectura (MVC) y reparto por integrante

```
run.py                     servidor HTTP local (sin Flask)                    [I4]
config.py                  límites de la API                                  [I4]
experimento_consola.py     Monte Carlo por consola → CSV                      [I3]
app/
├── modelo/                ─────────────── MODELO ───────────────
│   ├── aleatorios/        LCG, χ², distribuciones, validación               [I1]
│   ├── simulacion/        parámetros, demanda, escenarios, entidades,       [I2]
│   │                      calendario, colas (prioridad), motor DES
│   └── montecarlo/        réplicas, IC 95 %, metas de servicio, barrido     [I3]
├── controlador/           API, validación y tareas en segundo plano         [I4]
└── vista/                 ──────────────── VISTA ────────────────
    ├── templates/index.html                                                 [I5]
    └── static/
        ├── css/estilos.css        tema oscuro                               [I5]
        ├── fonts/                 Fira Sans y Bitter (OFL)                  [I5]
        └── js/
            ├── escena_3d.js       escena 3D isométrica y carriles del pasillo [I5]
            ├── app.js             núcleo: API, pestañas, configuración      [I4]
            ├── reproductor.js     reproducción de la traza + gráficos en vivo [I4]
            ├── graficos.js        librería de gráficos en canvas            [I3]
            ├── tab_montecarlo.js  vista del barrido de camillas             [I3]
            ├── tab_escenarios.js  vista de escenarios                       [I1]
            └── tab_validacion.js  vista de χ² y distribuciones              [I1]
tests/
├── test_aleatorios.py [I1] · test_motor.py [I2] · test_montecarlo.py [I3] · test_api.py [I4]
```

| # | Módulo | Debe saber explicar |
|---|---|---|
| **I1** | Números aleatorios + vistas de validación y escenarios | LCG, Hull–Dobell, χ², transformada inversa (exponencial y triangular por tramos), Erlang, Poisson, adelgazamiento, comparación de escenarios |
| **I2** | Motor DES | Calendario de eventos, los 3 eventos, cola con prioridad, regla de asignación de camillas, P<sub>sat</sub>, W<sub>q</sub>, L<sub>q</sub>, calentamiento, escenarios |
| **I3** | Monte Carlo + gráficos | Réplicas y semillas, números aleatorios comunes, IC 95 % con t de Student, box plot, metas de servicio y elección de C\* (menor capacidad que las cumple) |
| **I4** | Controlador e integración | Patrón MVC, servidor HTTP y API, validación, tareas en segundo plano, reproducción de la traza en la vista |
| **I5** | Vista 3D | Proyección isométrica, orden de pintado por profundidad, cámara, carriles de prioridad del pasillo, diseño de la interfaz |

### Subir a GitHub

1. I4 crea el repositorio, invita a los demás y sube `README.md`, `.gitignore`, `requirements.txt` y `pytest.ini`.
2. Cada integrante: `git clone …`, `git checkout -b modulo-N`, copia **solo sus archivos** (o descomprime su `integrante_N.zip` dentro del repositorio), `git add .`, `git commit -m "Módulo N: …"`, `git push -u origin modulo-N`.
3. Pull requests hacia `main` en orden **1 → 2 → 3 → 4 → 5**. Ningún archivo se repite entre módulos, así que no hay conflictos.
