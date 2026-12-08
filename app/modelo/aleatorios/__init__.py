"""Paquete de números y variables aleatorias (INTEGRANTE 1)."""
from .lcg import GeneradorLCG
from .chi_cuadrado import prueba_chi_cuadrado, ResultadoChiCuadrado
from . import distribuciones

__all__ = ["GeneradorLCG", "prueba_chi_cuadrado", "ResultadoChiCuadrado",
           "distribuciones"]
