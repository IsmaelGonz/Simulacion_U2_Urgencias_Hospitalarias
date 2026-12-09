"""Paquete de Monte Carlo, estadística y criterio de capacidad óptima (INTEGRANTE 3)."""
from .criterio import MetasServicio, elegir_optimo
from .experimento import (barrido_camillas, comparar_escenarios, replicas_escenario,
                          semillas_replicas)
from .estadistica import resumir, intervalo_confianza, resumen_caja

__all__ = ["MetasServicio", "elegir_optimo", "barrido_camillas", "comparar_escenarios",
           "replicas_escenario", "semillas_replicas", "resumir", "intervalo_confianza",
           "resumen_caja"]
