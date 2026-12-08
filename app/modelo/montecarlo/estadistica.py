"""
Estadística de las réplicas de Monte Carlo: media, varianza, IC 95 % (t de
Student), cuartiles y resumen para diagramas de caja.

    IC = media ± t_{1-alfa/2, n-1} * s / sqrt(n)

Responsable: INTEGRANTE 3 (Monte Carlo y análisis de resultados).
"""
from __future__ import annotations

from math import sqrt

from scipy.stats import t as t_student


def media(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def varianza(xs: list[float]) -> float:
    """Varianza muestral (n - 1)."""
    n = len(xs)
    if n < 2:
        return 0.0
    m = media(xs)
    return sum((x - m) ** 2 for x in xs) / (n - 1)


def desviacion(xs: list[float]) -> float:
    return sqrt(varianza(xs))


def intervalo_confianza(xs: list[float], nivel: float = 0.95) -> tuple[float, float, float]:
    """Devuelve (inferior, superior, semiancho)."""
    n = len(xs)
    m = media(xs)
    if n < 2:
        return m, m, 0.0
    t_crit = float(t_student.ppf(1 - (1 - nivel) / 2, n - 1))
    h = t_crit * desviacion(xs) / sqrt(n)
    return m - h, m + h, h


def percentil(xs: list[float], q: float) -> float:
    """Percentil con interpolación lineal (mismo criterio que numpy por defecto)."""
    if not xs:
        return 0.0
    s = sorted(xs)
    pos = (len(s) - 1) * q
    i = int(pos)
    f = pos - i
    if i + 1 < len(s):
        return s[i] + (s[i + 1] - s[i]) * f
    return s[i]


def resumen_caja(xs: list[float]) -> dict:
    """Cinco números + bigotes de Tukey (1.5 IQR) + atípicos para el box plot."""
    if not xs:
        return {}
    q1, q2, q3 = percentil(xs, 0.25), percentil(xs, 0.5), percentil(xs, 0.75)
    iqr = q3 - q1
    li, ls = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    dentro = [x for x in xs if li <= x <= ls]
    return {
        "min": min(xs), "q1": q1, "mediana": q2, "q3": q3, "max": max(xs),
        "bigote_inf": min(dentro) if dentro else q1,
        "bigote_sup": max(dentro) if dentro else q3,
        "atipicos": [x for x in xs if x < li or x > ls],
    }


def resumir(xs: list[float], nivel: float = 0.95) -> dict:
    lo, hi, h = intervalo_confianza(xs, nivel)
    return {
        "media": media(xs), "varianza": varianza(xs), "desviacion": desviacion(xs),
        "ic_inf": lo, "ic_sup": hi, "semiancho": h,
        "min": min(xs) if xs else 0.0, "max": max(xs) if xs else 0.0,
        "n": len(xs),
    }
