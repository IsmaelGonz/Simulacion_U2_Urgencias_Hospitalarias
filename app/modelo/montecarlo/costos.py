"""
Función de costo total esperado (Fórmula 10), expresada por DÍA de operación:

    CT(C) = C * C_camilla  +  L_q(C) * C_pasillo * 24  +  P_sat(C) * C_penalizacion

- C_camilla:       costo diario de mantener una camilla (USD/camilla·día)
- C_pasillo:       costo por paciente·hora en pasillo (riesgo clínico) (USD)
- C_penalizacion:  costo de un día completo en saturación (multas/legal) (USD/día)

Responsable: INTEGRANTE 3.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class ParametrosCosto:
    costo_camilla_dia: float = 180.0
    costo_pasillo_hora: float = 25.0
    costo_penalizacion_dia: float = 2500.0

    def validar(self) -> list[str]:
        e = []
        if self.costo_camilla_dia < 0 or self.costo_pasillo_hora < 0 \
                or self.costo_penalizacion_dia < 0:
            e.append("Los costos no pueden ser negativos")
        return e

    def to_dict(self) -> dict:
        return asdict(self)


def costo_total(camillas: int, lq: float, psat: float, c: ParametrosCosto) -> dict:
    camas = camillas * c.costo_camilla_dia
    pasillo = lq * c.costo_pasillo_hora * 24
    penal = psat * c.costo_penalizacion_dia
    return {"camillas": camas, "pasillo": pasillo, "penalizacion": penal,
            "total": camas + pasillo + penal}
