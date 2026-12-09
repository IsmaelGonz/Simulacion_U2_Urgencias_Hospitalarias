"""
Criterio para elegir la cantidad óptima de camillas (objetivo general):
equilibrar los tiempos de espera y la sobreocupación del pasillo.

    C* = la MENOR capacidad C cuyo promedio de réplicas cumple las tres metas
         P_sat(C) <= psat_max     fracción del tiempo con S(t) = C   (Fórmula 8)
         W_q(C)   <= wq_max_min   espera media en pasillo, minutos   (Fórmula 9)
         L_q(C)   <= lq_max       pacientes promedio en el pasillo   (Fórmula 9)

Por encima de C* agregar camillas apenas mejora el servicio; por debajo, la
espera y el pasillo crecen rápido (punto de inflexión del cuello de botella).

Responsable: INTEGRANTE 3 (Monte Carlo).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class MetasServicio:
    psat_max: float = 0.10          # 10 % del tiempo con todas las camillas ocupadas
    wq_max_min: float = 5.0         # 5 minutos de espera media en pasillo
    lq_max: float = 0.5             # medio paciente promedio en el pasillo

    def validar(self) -> list[str]:
        e = []
        if not 0 < self.psat_max <= 1:
            e.append("La meta de saturación debe estar entre 0 % y 100 %")
        if self.wq_max_min <= 0:
            e.append("La meta de espera debe ser mayor que 0 minutos")
        if self.lq_max <= 0:
            e.append("La meta de pacientes en pasillo debe ser mayor que 0")
        return e

    def evaluar(self, kpis: dict) -> dict:
        """Recibe los KPIs resumidos de un escenario y dice qué metas cumple."""
        psat = kpis["psat"]["media"] <= self.psat_max
        wq = kpis["wq"]["media"] * 60 <= self.wq_max_min
        lq = kpis["lq"]["media"] <= self.lq_max
        return {"psat": psat, "wq": wq, "lq": lq, "todas": psat and wq and lq}

    def to_dict(self) -> dict:
        return asdict(self)


def elegir_optimo(escenarios: list[dict]) -> dict | None:
    """Menor capacidad que cumple todas las metas (None si ninguna cumple)."""
    cumplen = [e for e in escenarios if e["metas"]["todas"]]
    return min(cumplen, key=lambda e: e["camillas"]) if cumplen else None
