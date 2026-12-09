"""
Experimento Monte Carlo completo desde la consola (para el informe):
M réplicas de 24 h (con 4 h de calentamiento) por capacidad, barrido de
camillas, elección de C* por metas de servicio y exportación a CSV.
El pasillo usa cola con prioridad por gravedad (usa --fifo para comparar).

    python experimento_consola.py                       # 24 h x 100 réplicas, C = 14..24
    python experimento_consola.py --psat-max 5 --wq-max 3 --lq-max 0.3
    python experimento_consola.py --workers 4 --salida resultados/barrido.csv

Responsable: INTEGRANTE 3 (Monte Carlo).
"""
import argparse
import csv
import os
import sys
import time

from app.modelo.montecarlo import MetasServicio, barrido_camillas
from app.modelo.simulacion import ParametrosSimulacion


def barra(hechas: int, total: int, inicio: float) -> None:
    f = hechas / total
    eta = (time.perf_counter() - inicio) / f * (1 - f) if f else 0
    sys.stdout.write(f"\r  [{'#' * int(f * 40):<40}] {hechas}/{total}  ETA {eta:5.0f}s")
    sys.stdout.flush()


def main() -> None:
    ap = argparse.ArgumentParser(description="Barrido Monte Carlo de camillas")
    ap.add_argument("--dias", type=int, default=1, help="Días por réplica (1 = 24 h)")
    ap.add_argument("--replicas", type=int, default=100)
    ap.add_argument("--cmin", type=int, default=14)
    ap.add_argument("--cmax", type=int, default=24)
    ap.add_argument("--paso", type=int, default=1)
    ap.add_argument("--semilla", type=int, default=12345)
    ap.add_argument("--fifo", action="store_true", help="Pasillo FIFO en lugar de prioridad por gravedad")
    ap.add_argument("--workers", type=int, default=None, help="Procesos (por defecto núcleos-1)")
    ap.add_argument("--psat-max", type=float, default=10.0, help="Meta de saturación, en %%")
    ap.add_argument("--wq-max", type=float, default=5.0, help="Meta de espera en pasillo, en minutos")
    ap.add_argument("--lq-max", type=float, default=0.5, help="Meta de pacientes en pasillo")
    ap.add_argument("--salida", default="resultados/barrido_camillas.csv")
    a = ap.parse_args()

    p = ParametrosSimulacion(dias=a.dias, semilla=a.semilla,
                             prioridad_por_gravedad=not a.fifo)
    metas = MetasServicio(a.psat_max / 100, a.wq_max, a.lq_max)
    errores = metas.validar()
    if errores:
        sys.exit("  " + "; ".join(errores))
    print(f"\n  Monte Carlo: C = {a.cmin}..{a.cmax}, {a.replicas} réplicas x {a.dias * 24} h "
          f"(incluye {p.calentamiento_h:.0f} h de calentamiento)")
    print(f"  Metas: P_sat <= {a.psat_max:g} %, W_q <= {a.wq_max:g} min, L_q <= {a.lq_max:g}\n")
    inicio = time.perf_counter()
    r = barrido_camillas(p, a.cmin, a.cmax, a.replicas, metas, paso=a.paso,
                         workers=a.workers, progreso=lambda h, t: barra(h, t, inicio))
    print(f"\n\n  Terminado en {r['segundos']:.1f} s con {r['workers']} proceso(s)\n")

    cab = (f"  {'C':>3} | {'P_sat %':>14} | {'W_q min':>14} | {'L_q':>12} | "
           f"{'LOS h':>6} | {'Util %':>6} | Metas")
    print(cab)
    print("  " + "-" * (len(cab) + 6))
    for e in r["escenarios"]:
        k = e["kpis"]
        marca = "  <-- C*" if e["camillas"] == r["optimo"] else ""
        cumple = "sí" if e["metas"]["todas"] else "no"
        print(f"  {e['camillas']:>3} | {k['psat']['media']*100:6.2f} ±{k['psat']['semiancho']*100:5.2f} | "
              f"{k['wq']['media']*60:6.2f} ±{k['wq']['semiancho']*60:5.2f} | "
              f"{k['lq']['media']:5.2f} ±{k['lq']['semiancho']:4.2f} | {k['los']['media']:6.2f} | "
              f"{k['utilizacion']['media']*100:6.1f} | {cumple}{marca}")
    print(f"\n  {r['recomendacion']}\n")

    os.makedirs(os.path.dirname(a.salida) or ".", exist_ok=True)
    columnas = ["psat", "wq", "var_wq", "lq", "lq_little", "los", "utilizacion",
                "espera_triaje", "prob_esperar", "llegadas", "atendidos", "pendientes_pasillo"]
    with open(a.salida, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["camillas"] + [f"{c}_{s}" for c in columnas
                                   for s in ("media", "varianza", "ic_inf", "ic_sup")] + ["cumple_metas"])
        for e in r["escenarios"]:
            w.writerow([e["camillas"]] + [e["kpis"][c][s] for c in columnas
                                          for s in ("media", "varianza", "ic_inf", "ic_sup")]
                       + [e["metas"]["todas"]])
    print(f"  CSV guardado en {a.salida}\n")


if __name__ == "__main__":   # obligatorio en Windows para usar varios procesos
    main()
