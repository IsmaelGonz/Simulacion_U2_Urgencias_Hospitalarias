"""
Prueba de bondad de ajuste Chi-cuadrado para validar la uniformidad del LCG.

    chi2_0 = sum_{i=1..k} (O_i - E_i)^2 / E_i   <   chi2_{alfa, k-1}   (Fórmula 2)

Responsable: INTEGRANTE 1.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from scipy.stats import chi2


@dataclass
class ResultadoChiCuadrado:
    n: int
    k: int
    alfa: float
    grados_libertad: int
    limites: list[float]
    observadas: list[int]
    esperadas: list[float]
    contribuciones: list[float]
    chi2_calculado: float
    chi2_critico: float
    p_valor: float
    acepta_h0: bool

    def to_dict(self) -> dict:
        d = asdict(self)
        d["conclusion"] = (
            "No se rechaza H0: los números son uniformes en [0,1)"
            if self.acepta_h0 else
            "Se rechaza H0: los números NO son uniformes"
        )
        return d


def frecuencias_observadas(muestras: list[float], k: int) -> list[int]:
    """Cuenta cuántos U caen en cada uno de los k intervalos iguales de [0,1)."""
    obs = [0] * k
    for u in muestras:
        i = int(u * k)
        if i >= k:          # protección por si u == 1.0
            i = k - 1
        elif i < 0:
            i = 0
        obs[i] += 1
    return obs


def prueba_chi_cuadrado(muestras: list[float], k: int = 10,
                        alfa: float = 0.05) -> ResultadoChiCuadrado:
    n = len(muestras)
    if n == 0:
        raise ValueError("Se necesitan muestras para la prueba")
    if k < 2:
        raise ValueError("Se necesitan al menos 2 intervalos")
    if not 0 < alfa < 1:
        raise ValueError("alfa debe estar entre 0 y 1")

    observadas = frecuencias_observadas(muestras, k)
    e = n / k
    esperadas = [e] * k
    contribuciones = [(o - e) ** 2 / e for o in observadas]
    chi2_0 = sum(contribuciones)
    gl = k - 1
    critico = float(chi2.ppf(1 - alfa, gl))
    p_valor = float(chi2.sf(chi2_0, gl))
    return ResultadoChiCuadrado(
        n=n, k=k, alfa=alfa, grados_libertad=gl,
        limites=[i / k for i in range(k + 1)],
        observadas=observadas, esperadas=esperadas,
        contribuciones=contribuciones,
        chi2_calculado=chi2_0, chi2_critico=critico,
        p_valor=p_valor, acepta_h0=chi2_0 < critico,
    )
