"""
Generación de variables aleatorias a partir del LCG.

    Exponencial (Fórmula 3)   T = -(1/lambda) ln(U)                transformada inversa
    Triangular                deducida por tramos a mano            transformada inversa
    Erlang-k  (Fórmula 5)     T = -(1/mu) ln( prod_{i=1..k} U_i )   convolución
    Poisson                   búsqueda secuencial sobre la FDA      transformada inversa discreta
    Discreta (gravedad 1-5)   búsqueda sobre la FDA acumulada       transformada inversa discreta
    NHPP lambda(t)            adelgazamiento (thinning) de Lewis-Shedler

Responsable: INTEGRANTE 1.
"""
from __future__ import annotations

from math import exp, log, sqrt
from typing import Callable, Sequence

from .lcg import GeneradorLCG


# ---------------------------------------------------------------- continuas
def exponencial(gen: GeneradorLCG, tasa: float) -> float:
    """F(t) = 1 - e^{-lambda t}  =>  t = -ln(U)/lambda  (usamos U en lugar de 1-U)."""
    if tasa <= 0:
        raise ValueError("La tasa de la exponencial debe ser > 0")
    return -log(gen.uniforme_abierta()) / tasa


def triangular(gen: GeneradorLCG, a: float, m: float, b: float) -> float:
    """
    Transformada inversa por tramos de la Triangular(a, m, b).

    FDA:
        F(x) = (x-a)^2 / ((b-a)(m-a))          a <= x <= m
        F(x) = 1 - (b-x)^2 / ((b-a)(b-m))      m <  x <= b
    El quiebre está en F(m) = (m-a)/(b-a). Despejando x:
        si U <  (m-a)/(b-a):  x = a + sqrt( U (b-a)(m-a) )
        si U >= (m-a)/(b-a):  x = b - sqrt( (1-U)(b-a)(b-m) )
    """
    if not a <= m <= b or a == b:
        raise ValueError("La triangular requiere a <= m <= b y a < b")
    u = gen.siguiente()
    fc = (m - a) / (b - a)
    if u < fc:
        return a + sqrt(u * (b - a) * (m - a))
    return b - sqrt((1 - u) * (b - a) * (b - m))


def erlang(gen: GeneradorLCG, k: int, mu: float) -> float:
    """Suma de k exponenciales(mu) = -(1/mu) ln(U_1 U_2 ... U_k)."""
    if k < 1:
        raise ValueError("k debe ser >= 1")
    if mu <= 0:
        raise ValueError("mu debe ser > 0")
    producto = 1.0
    for _ in range(int(k)):
        producto *= gen.uniforme_abierta()
    return -log(producto) / mu


# ---------------------------------------------------------------- discretas
def poisson(gen: GeneradorLCG, lam: float) -> int:
    """Transformada inversa discreta: menor i tal que U < F(i)."""
    if lam < 0:
        raise ValueError("lambda debe ser >= 0")
    if lam == 0:
        return 0
    u = gen.siguiente()
    i = 0
    p = exp(-lam)
    f = p
    while u >= f and i < 10_000:
        i += 1
        p *= lam / i
        f += p
    return i


def discreta(gen: GeneradorLCG, valores: Sequence, probabilidades: Sequence[float]):
    """Elige un valor según sus probabilidades (p.ej. gravedad 1..5)."""
    if len(valores) != len(probabilidades) or not valores:
        raise ValueError("valores y probabilidades deben tener igual longitud")
    total = float(sum(probabilidades))
    if total <= 0:
        raise ValueError("La suma de probabilidades debe ser > 0")
    u = gen.siguiente() * total
    acumulada = 0.0
    for v, p in zip(valores, probabilidades):
        acumulada += p
        if u < acumulada:
            return v
    return valores[-1]


# ---------------------------------------------------------------- NHPP
def siguiente_llegada_nhpp(gen: GeneradorLCG, t: float,
                           tasa: Callable[[float], float],
                           tasa_max: float) -> float:
    """
    Proceso de Poisson NO homogéneo con tasa lambda(t) (pacientes/hora).

    Se generan candidatos con la tasa máxima (exponencial por transformada
    inversa) y se aceptan con probabilidad lambda(t)/lambda_max.
    """
    if tasa_max <= 0:
        raise ValueError("La tasa máxima debe ser > 0")
    while True:
        t += exponencial(gen, tasa_max)
        if gen.siguiente() <= tasa(t) / tasa_max:
            return t


# ---------------------------------------------------------------- teoría
def momentos_teoricos(distribucion: str, **p) -> dict:
    """Media y varianza teóricas para validar las muestras."""
    if distribucion == "exponencial":
        lam = p["tasa"]
        return {"media": 1 / lam, "varianza": 1 / lam ** 2}
    if distribucion == "triangular":
        a, m, b = p["a"], p["m"], p["b"]
        media = (a + m + b) / 3
        var = (a * a + m * m + b * b - a * m - a * b - m * b) / 18
        return {"media": media, "varianza": var}
    if distribucion == "erlang":
        k, mu = p["k"], p["mu"]
        return {"media": k / mu, "varianza": k / mu ** 2}
    if distribucion == "poisson":
        return {"media": p["lam"], "varianza": p["lam"]}
    raise ValueError(f"Distribución desconocida: {distribucion}")


def pdf_triangular(x: float, a: float, m: float, b: float) -> float:
    if x < a or x > b:
        return 0.0
    if x < m:
        return 2 * (x - a) / ((b - a) * (m - a)) if m > a else 0.0
    return 2 * (b - x) / ((b - a) * (b - m)) if b > m else 0.0


def pdf_erlang(x: float, k: int, mu: float) -> float:
    if x < 0:
        return 0.0
    fact = 1.0
    for i in range(2, k):
        fact *= i
    return (mu ** k) * (x ** (k - 1)) * exp(-mu * x) / fact


def pdf_exponencial(x: float, tasa: float) -> float:
    return tasa * exp(-tasa * x) if x >= 0 else 0.0


def pmf_poisson(i: int, lam: float) -> float:
    p = exp(-lam)
    for j in range(1, i + 1):
        p *= lam / j
    return p
