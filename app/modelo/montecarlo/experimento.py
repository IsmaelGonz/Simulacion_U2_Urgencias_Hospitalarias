"""
Experimento Monte Carlo (Etapas 7-8 del informe).

- N réplicas independientes por escenario (semillas derivadas del LCG maestro).
- Barrido de camillas C en [C_min, C_max] con NÚMEROS ALEATORIOS COMUNES:
  todas las capacidades usan las mismas semillas, así las diferencias entre
  escenarios se deben a C y no al azar (reducción de varianza).
- Se elige C* = argmin E[CT(C)].

Responsable: INTEGRANTE 3.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Callable

from ..aleatorios.lcg import GeneradorLCG
from ..simulacion.motor import simular
from ..simulacion.parametros import ParametrosSimulacion
from .costos import ParametrosCosto, costo_total
from .estadistica import resumir, resumen_caja

KPIS = ["psat", "wq", "var_wq", "wq_max", "lq", "lq_little", "los", "utilizacion",
        "espera_triaje", "prob_esperar", "cola_max", "atendidos", "llegadas",
        "pendientes_pasillo"]

Progreso = Callable[[int, int], None]


def semillas_replicas(semilla_maestra: int, n: int, p: ParametrosSimulacion) -> list[int]:
    """Cada réplica recibe una semilla tomada de la secuencia del LCG maestro."""
    maestro = GeneradorLCG(semilla_maestra, p.lcg_a, p.lcg_c, p.lcg_m)
    return [maestro.siguiente_entero() for _ in range(n)]


def _tarea_replica(args: tuple[dict, int]) -> dict:
    """Función de nivel superior (picklable) para el pool de procesos."""
    datos, semilla = args
    return simular(ParametrosSimulacion.from_dict(datos), semilla).to_dict()


def resumir_escenario(camillas: int, replicas: list[dict], costos: ParametrosCosto) -> dict:
    resumen = {k: resumir([r[k] for r in replicas]) for k in KPIS}
    ct = [costo_total(camillas, r["lq"], r["psat"], costos) for r in replicas]
    for parte in ("camillas", "pasillo", "penalizacion", "total"):
        resumen[f"costo_{parte}"] = resumir([c[parte] for c in ct])
    wq_g = {}
    for g in ("1", "2", "3", "4", "5"):
        vals = [r["wq_por_gravedad"].get(g, r["wq_por_gravedad"].get(int(g), 0.0))
                for r in replicas]
        wq_g[g] = resumir(vals)["media"]
    return {
        "camillas": camillas,
        "replicas": len(replicas),
        "kpis": resumen,
        "wq_por_gravedad": wq_g,
        "caja_wq": resumen_caja([r["wq"] for r in replicas]),
        "caja_psat": resumen_caja([r["psat"] for r in replicas]),
        "valores_wq": [r["wq"] for r in replicas],
    }


def _ejecutar(tareas: list[tuple[int, dict, int]], workers: int,
              progreso: Progreso | None) -> dict[int, list[dict]]:
    """Corre todas las réplicas (en paralelo si se puede) agrupadas por C."""
    total = len(tareas)
    salida: dict[int, list[dict]] = {}
    hechas = 0

    def registrar(c, res):
        nonlocal hechas
        salida.setdefault(c, []).append(res)
        hechas += 1
        if progreso:
            progreso(hechas, total)

    if workers > 1 and total > 1:
        try:
            with ProcessPoolExecutor(max_workers=workers) as pool:
                futuros = {pool.submit(_tarea_replica, (d, s)): c for c, d, s in tareas}
                for f in as_completed(futuros):
                    registrar(futuros[f], f.result())
            return salida
        except Exception:          # p.ej. entorno sin multiprocessing: seguimos en serie
            salida.clear()
            hechas = 0
    for c, d, s in tareas:
        registrar(c, _tarea_replica((d, s)))
    return salida


def barrido_camillas(p: ParametrosSimulacion, c_min: int, c_max: int,
                     n_replicas: int, costos: ParametrosCosto | None = None,
                     paso: int = 1, workers: int | None = None,
                     progreso: Progreso | None = None) -> dict:
    costos = costos or ParametrosCosto()
    if c_min < 1 or c_max < c_min:
        raise ValueError("Se requiere 1 <= C_min <= C_max")
    if n_replicas < 2:
        raise ValueError("Se requieren al menos 2 réplicas para el IC")
    workers = workers if workers is not None else max(1, (os.cpu_count() or 2) - 1)

    inicio = time.perf_counter()
    semillas = semillas_replicas(p.semilla, n_replicas, p)
    capacidades = list(range(c_min, c_max + 1, max(1, paso)))
    tareas = [(c, p.copia(camillas=c).to_dict(), s) for c in capacidades for s in semillas]
    por_c = _ejecutar(tareas, workers, progreso)

    escenarios = [resumir_escenario(c, por_c[c], costos) for c in capacidades]
    optimo = min(escenarios, key=lambda e: e["kpis"]["costo_total"]["media"])
    return {
        "escenarios": escenarios,
        "optimo": optimo["camillas"],
        "recomendacion": _recomendacion(escenarios, optimo),
        "costos": costos.to_dict(),
        "parametros": p.to_dict(),
        "replicas": n_replicas,
        "semillas": semillas,
        "segundos": time.perf_counter() - inicio,
        "workers": workers,
    }


def _recomendacion(escenarios: list[dict], optimo: dict) -> str:
    k = optimo["kpis"]
    texto = (
        f"Con {optimo['camillas']} camillas se obtiene el menor costo total esperado "
        f"(USD {k['costo_total']['media']:,.0f}/día, IC95% "
        f"[{k['costo_total']['ic_inf']:,.0f}; {k['costo_total']['ic_sup']:,.0f}]). "
        f"P_sat = {k['psat']['media']:.1%}, W_q = {k['wq']['media'] * 60:.1f} min, "
        f"L_q = {k['lq']['media']:.2f} pacientes."
    )
    capacidades = [e["camillas"] for e in escenarios]
    if len(capacidades) > 1 and optimo["camillas"] == max(capacidades):
        texto += (" El mínimo quedó en el límite superior probado: amplía C máx para "
                  "confirmar que no existe una capacidad aún más económica.")
    elif len(capacidades) > 1 and optimo["camillas"] == min(capacidades):
        texto += (" El mínimo quedó en el límite inferior probado: reduce C mín para "
                  "confirmar el resultado.")
    inestables = [e["camillas"] for e in escenarios
                  if e["kpis"]["pendientes_pasillo"]["media"] > 5]
    if inestables:
        lista = ", ".join(str(c) for c in inestables)
        texto += (f" Con C = {lista} quedan en promedio más de 5 pacientes en el pasillo "
                  f"al cierre del horizonte (riesgo de inestabilidad).")
    return texto


def replicas_escenario(p: ParametrosSimulacion, n_replicas: int,
                       costos: ParametrosCosto | None = None,
                       workers: int = 1, progreso: Progreso | None = None) -> dict:
    """Monte Carlo de un solo escenario (C fijo)."""
    r = barrido_camillas(p, p.camillas, p.camillas, n_replicas, costos,
                         workers=workers, progreso=progreso)
    return r["escenarios"][0]


def comparar_escenarios(p: ParametrosSimulacion, escenarios: list, n_replicas: int,
                        costos: ParametrosCosto | None = None, workers: int | None = None,
                        progreso: Progreso | None = None) -> dict:
    """
    Monte Carlo de varios escenarios de demanda (vacío, medio, lleno) con la
    MISMA capacidad C y las MISMAS semillas (números aleatorios comunes).
    `escenarios` es una lista de objetos con .clave, .nombre y .aplicar(p).
    """
    costos = costos or ParametrosCosto()
    if n_replicas < 2:
        raise ValueError("Se requieren al menos 2 réplicas para el IC")
    workers = workers if workers is not None else max(1, (os.cpu_count() or 2) - 1)
    inicio = time.perf_counter()
    semillas = semillas_replicas(p.semilla, n_replicas, p)
    tareas = [(i, e.aplicar(p).to_dict(), s)
              for i, e in enumerate(escenarios) for s in semillas]
    por_escenario = _ejecutar(tareas, workers, progreso)

    salida = []
    for i, e in enumerate(escenarios):
        res = resumir_escenario(p.camillas, por_escenario[i], costos)
        res.update({"clave": e.clave, "nombre": e.nombre, "descripcion": e.descripcion,
                    "pacientes_dia": round(sum(e.tasas()), 1)})
        salida.append(res)
    return {
        "escenarios": salida,
        "camillas": p.camillas,
        "replicas": n_replicas,
        "dias": p.dias,
        "costos": costos.to_dict(),
        "segundos": time.perf_counter() - inicio,
        "workers": workers,
    }
