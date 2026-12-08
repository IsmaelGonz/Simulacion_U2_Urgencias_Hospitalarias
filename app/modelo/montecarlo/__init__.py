"""Paquete de Monte Carlo, estadística y costos (INTEGRANTE 3)."""
from .costos import ParametrosCosto, costo_total
from .experimento import (barrido_camillas, comparar_escenarios, replicas_escenario,
                          semillas_replicas)
from .estadistica import resumir, intervalo_confianza, resumen_caja

__all__ = ["ParametrosCosto", "costo_total", "barrido_camillas", "comparar_escenarios",
           "replicas_escenario", "semillas_replicas", "resumir",
           "intervalo_confianza", "resumen_caja"]
