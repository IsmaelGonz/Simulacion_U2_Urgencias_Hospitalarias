"""
Tasa de llegadas lambda(t) del Proceso de Poisson No Homogéneo.

lambda(t) = tasa_horaria[hora(t)] * (factor_fin_semana si es noche de viernes/sábado)

Responsable: INTEGRANTE 2.
"""
from __future__ import annotations

from .parametros import ParametrosSimulacion, DIAS_SEMANA

VIERNES, SABADO = 4, 5


class PerfilDemanda:
    def __init__(self, p: ParametrosSimulacion):
        self.tasas = list(p.tasas_horarias)
        self.factor = p.factor_fin_semana
        self.dia_inicio = p.dia_inicio
        self.ini_noche = p.hora_inicio_noche
        self.fin_noche = p.hora_fin_noche
        self.tasa_max = max(self.tasas) * max(1.0, self.factor)

    def dia_semana(self, t: float) -> int:
        return (int(t // 24) + self.dia_inicio) % 7

    def es_pico_fin_semana(self, t: float) -> bool:
        """Noche de viernes o sábado: de hora_inicio_noche hasta hora_fin_noche del día siguiente."""
        hora = t % 24
        dia = self.dia_semana(t)
        if hora >= self.ini_noche:
            return dia in (VIERNES, SABADO)
        if hora < self.fin_noche:
            return (dia - 1) % 7 in (VIERNES, SABADO)
        return False

    def tasa(self, t: float) -> float:
        base = self.tasas[int(t % 24)]
        return base * self.factor if self.es_pico_fin_semana(t) else base

    def etiqueta_tiempo(self, t: float) -> str:
        h = t % 24
        return f"{DIAS_SEMANA[self.dia_semana(t)]} {int(h):02d}:{int((h % 1) * 60):02d}"

    def perfil_semanal(self) -> list[float]:
        """168 valores de lambda (una semana, hora a hora) para graficar."""
        return [self.tasa(h + 0.5) for h in range(168)]
