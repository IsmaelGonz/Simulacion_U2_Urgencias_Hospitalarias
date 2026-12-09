"""
Experimento Monte Carlo (Etapas 7-8 del informe).

- N réplicas independientes por escenario (semillas derivadas del LCG maestro).
- Barrido de camillas C en [C_min, C_max] con NÚMEROS ALEATORIOS COMUNES:
  todas las capacidades usan las mismas semillas, así las diferencias entre
  escenarios se deben a C y no al azar (reducción de varianza).
- Se elige C* = la menor capacidad que cumple las metas de servicio
  (P_sat, W_q y L_q; ver criterio.py), tal como pide el objetivo general.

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
from .criterio import MetasServicio, elegir_optimo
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


def resumir_escenario(camillas: int, replicas: list[dict]) -> dict:
    resumen = {k: resumir([r[k] for r in replicas]) for k in KPIS}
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
                     n_replicas: int, metas: MetasServicio | None = None,
                     paso: int = 1, workers: int | None = None,
                     progreso: Progreso | None = None) -> dict:
    metas = metas or MetasServicio()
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

    escenarios = [resumir_escenario(c, por_c[c]) for c in capacidades]
    for e in escenarios:
        e["metas"] = metas.evaluar(e["kpis"])
    optimo = elegir_optimo(escenarios)
    return {
        "escenarios": escenarios,
        "optimo": optimo["camillas"] if optimo else None,
        "recomendacion": _recomendacion(escenarios, optimo, metas),
        "metas": metas.to_dict(),
        "parametros": p.to_dict(),
        "replicas": n_replicas,
        "semillas": semillas,
        "segundos": time.perf_counter() - inicio,
        "workers": workers,
    }


def _recomendacion(escenarios: list[dict], optimo: dict | None, metas: MetasServicio) -> str:
    meta_txt = (f"P_sat ≤ {metas.psat_max:.0%}, W_q ≤ {metas.wq_max_min:g} min y "
                f"L_q ≤ {metas.lq_max:g} pacientes")
    capacidades = [e["camillas"] for e in escenarios]
    if optimo is None:
        texto = (f"Ninguna capacidad entre {min(capacidades)} y {max(capacidades)} camillas cumple "
                 f"las metas ({meta_txt}). Amplía C máx o revisa las metas.")
    else:
        k = optimo["kpis"]
        texto = (
            f"{optimo['camillas']} camillas es la menor capacidad que cumple las metas ({meta_txt}): "
            f"P_sat = {k['psat']['media']:.1%} (IC95% {k['psat']['ic_inf']:.1%} a {k['psat']['ic_sup']:.1%}), "
            f"W_q = {k['wq']['media'] * 60:.1f} min (IC95% {k['wq']['ic_inf'] * 60:.1f} a "
            f"{k['wq']['ic_sup'] * 60:.1f}) y L_q = {k['lq']['media']:.2f} pacientes."
        )
        i = escenarios.index(optimo)
        if i > 0:
            ant = escenarios[i - 1]
            nombres = {"psat": "P_sat", "wq": "W_q", "lq": "L_q"}
            falla = [nombres[n] for n in nombres if not ant["metas"][n]]
            if falla:
                texto += (f" Con {ant['camillas']} camillas no se cumple {', '.join(falla)} "
                          f"(P_sat = {ant['kpis']['psat']['media']:.1%}, "
                          f"W_q = {ant['kpis']['wq']['media'] * 60:.1f} min).")
        if i + 1 < len(escenarios):
            sig = escenarios[i + 1]
            ahorro = (optimo["kpis"]["wq"]["media"] - sig["kpis"]["wq"]["media"]) * 60
            texto += (f" Pasar a {sig['camillas']} camillas solo reduce W_q en {ahorro:.1f} min.")
        if len(capacidades) > 1 and optimo["camillas"] == min(capacidades):
            texto += " Ya la capacidad mínima probada cumple: reduce C mín para confirmar que no bastan menos camillas."
    inestables = [e["camillas"] for e in escenarios
                  if e["kpis"]["pendientes_pasillo"]["media"] > 5]
    if inestables:
        lista = ", ".join(str(c) for c in inestables)
        texto += (f" Con C = {lista} quedan en promedio más de 5 pacientes en el pasillo "
                  f"al cierre del horizonte (riesgo de inestabilidad).")
    return texto


def replicas_escenario(p: ParametrosSimulacion, n_replicas: int,
                       workers: int = 1, progreso: Progreso | None = None) -> dict:
    """Monte Carlo de un solo escenario (C fijo)."""
    r = barrido_camillas(p, p.camillas, p.camillas, n_replicas,
                         workers=workers, progreso=progreso)
    return r["escenarios"][0]


def comparar_escenarios(p: ParametrosSimulacion, escenarios: list, n_replicas: int,
                        workers: int | None = None,
                        progreso: Progreso | None = None) -> dict:
    """
    Monte Carlo de varios escenarios de demanda (vacío, medio, lleno) con la
    MISMA capacidad C y las MISMAS semillas (números aleatorios comunes).
    `escenarios` es una lista de objetos con .clave, .nombre y .aplicar(p).
    """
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
        res = resumir_escenario(p.camillas, por_escenario[i])
        res.update({"clave": e.clave, "nombre": e.nombre, "descripcion": e.descripcion,
                    "pacientes_dia": round(sum(e.tasas()), 1)})
        salida.append(res)
    return {
        "escenarios": salida,
        "camillas": p.camillas,
        "replicas": n_replicas,
        "dias": p.dias,
        "segundos": time.perf_counter() - inicio,
        "workers": workers,
    }
