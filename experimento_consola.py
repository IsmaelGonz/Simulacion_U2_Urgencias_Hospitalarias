"""
Experimento Monte Carlo completo desde la consola (para el informe):
365 días x N réplicas por capacidad, barrido de camillas y exportación a CSV.
El pasillo usa cola con prioridad por gravedad (usa --fifo para comparar).

    python experimento_consola.py                       # 365 días x 100 réplicas, C = 14..24
    python experimento_consola.py --dias 30 --replicas 30 --cmin 12 --cmax 22
    python experimento_consola.py --workers 4 --salida resultados/barrido.csv

Responsable: INTEGRANTE 3 (Monte Carlo).
"""
import argparse
import csv
import os
import sys
import time

from app.modelo.montecarlo import ParametrosCosto, barrido_camillas
from app.modelo.simulacion import ParametrosSimulacion


def barra(hechas: int, total: int, inicio: float) -> None:
    f = hechas / total
    eta = (time.perf_counter() - inicio) / f * (1 - f) if f else 0
    sys.stdout.write(f"\r  [{'#' * int(f * 40):<40}] {hechas}/{total}  ETA {eta:5.0f}s")
    sys.stdout.flush()


def main() -> None:
    ap = argparse.ArgumentParser(description="Barrido Monte Carlo de camillas")
    ap.add_argument("--dias", type=int, default=365)
    ap.add_argument("--replicas", type=int, default=100)
    ap.add_argument("--cmin", type=int, default=14)
    ap.add_argument("--cmax", type=int, default=24)
    ap.add_argument("--paso", type=int, default=1)
    ap.add_argument("--semilla", type=int, default=12345)
    ap.add_argument("--fifo", action="store_true", help="Pasillo FIFO en lugar de prioridad por gravedad")
    ap.add_argument("--workers", type=int, default=None, help="Procesos (por defecto núcleos-1)")
    ap.add_argument("--costo-camilla", type=float, default=180.0)
    ap.add_argument("--costo-pasillo", type=float, default=25.0)
    ap.add_argument("--costo-penalizacion", type=float, default=2500.0)
    ap.add_argument("--salida", default="resultados/barrido_camillas.csv")
    a = ap.parse_args()

    p = ParametrosSimulacion(dias=a.dias, semilla=a.semilla,
                             prioridad_por_gravedad=not a.fifo)
    costos = ParametrosCosto(a.costo_camilla, a.costo_pasillo, a.costo_penalizacion)
    print(f"\n  Monte Carlo: C = {a.cmin}..{a.cmax}, {a.replicas} réplicas x {a.dias} días "
          f"(incluye {p.calentamiento_h:.0f} h de calentamiento)\n")
    inicio = time.perf_counter()
    r = barrido_camillas(p, a.cmin, a.cmax, a.replicas, costos, paso=a.paso,
                         workers=a.workers, progreso=lambda h, t: barra(h, t, inicio))
    print(f"\n\n  Terminado en {r['segundos']:.1f} s con {r['workers']} proceso(s)\n")

    cab = f"  {'C':>3} | {'P_sat %':>14} | {'W_q min':>14} | {'L_q':>12} | {'LOS h':>6} | {'Util %':>6} | {'CT USD/día':>16}"
    print(cab)
    print("  " + "-" * (len(cab) - 2))
    for e in r["escenarios"]:
        k = e["kpis"]
        marca = "  <-- C*" if e["camillas"] == r["optimo"] else ""
        print(f"  {e['camillas']:>3} | {k['psat']['media']*100:6.2f} ±{k['psat']['semiancho']*100:5.2f} | "
              f"{k['wq']['media']*60:6.2f} ±{k['wq']['semiancho']*60:5.2f} | "
              f"{k['lq']['media']:5.2f} ±{k['lq']['semiancho']:4.2f} | {k['los']['media']:6.2f} | "
              f"{k['utilizacion']['media']*100:6.1f} | {k['costo_total']['media']:8.0f} ±{k['costo_total']['semiancho']:5.0f}{marca}")
    print(f"\n  {r['recomendacion']}\n")

    os.makedirs(os.path.dirname(a.salida) or ".", exist_ok=True)
    columnas = ["psat", "wq", "var_wq", "lq", "lq_little", "los", "utilizacion",
                "espera_triaje", "prob_esperar", "pendientes_pasillo", "costo_total"]
    with open(a.salida, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["camillas"] + [f"{c}_{s}" for c in columnas
                                   for s in ("media", "varianza", "ic_inf", "ic_sup")])
        for e in r["escenarios"]:
            w.writerow([e["camillas"]] + [e["kpis"][c][s] for c in columnas
                                          for s in ("media", "varianza", "ic_inf", "ic_sup")])
    print(f"  CSV guardado en {a.salida}\n")


if __name__ == "__main__":   # obligatorio en Windows para usar varios procesos
    main()
