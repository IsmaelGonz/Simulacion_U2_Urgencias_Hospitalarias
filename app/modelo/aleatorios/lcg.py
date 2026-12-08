"""
Generador Congruencial Lineal (LCG) propio.

    X_{n+1} = (a * X_n + c) mod m          (Fórmula 1)
    U_n     = X_n / m          ->  U_n en [0, 1)

Responsable: INTEGRANTE 1 (módulo de números aleatorios).
"""
from __future__ import annotations

from math import gcd

# Parámetros de "Numerical Recipes": cumplen Hull-Dobell con m = 2^32
A_DEFECTO = 1664525
C_DEFECTO = 1013904223
M_DEFECTO = 2 ** 32


def _factores_primos(n: int) -> set[int]:
    """Factores primos distintos de n (n pequeño o potencia de 2)."""
    factores, d = set(), 2
    while d * d <= n:
        while n % d == 0:
            factores.add(d)
            n //= d
        d += 1
    if n > 1:
        factores.add(n)
    return factores


class GeneradorLCG:
    """Generador de números pseudoaleatorios uniformes U(0, 1)."""

    def __init__(self, semilla: int = 12345, a: int = A_DEFECTO,
                 c: int = C_DEFECTO, m: int = M_DEFECTO):
        if m <= 1:
            raise ValueError("El módulo m debe ser mayor que 1")
        if not 0 < a < m:
            raise ValueError("El multiplicador a debe cumplir 0 < a < m")
        if not 0 <= c < m:
            raise ValueError("El incremento c debe cumplir 0 <= c < m")
        if semilla < 0:
            raise ValueError("La semilla debe ser no negativa")
        self.a, self.c, self.m = int(a), int(c), int(m)
        self.semilla = int(semilla) % self.m
        self.x = self.semilla
        self.contador = 0

    # ------------------------------------------------------------------ #
    def siguiente_entero(self) -> int:
        """Avanza la recurrencia y devuelve X_{n+1}."""
        self.x = (self.a * self.x + self.c) % self.m
        self.contador += 1
        return self.x

    def siguiente(self) -> float:
        """U_n = X_n / m  en [0, 1)."""
        return self.siguiente_entero() / self.m

    def uniforme_abierta(self) -> float:
        """U en (0, 1): evita ln(0) en la transformada inversa."""
        u = self.siguiente()
        while u == 0.0:
            u = self.siguiente()
        return u

    def generar(self, n: int) -> list[float]:
        """Lista con n uniformes consecutivos."""
        return [self.siguiente() for _ in range(int(n))]

    def reiniciar(self, semilla: int | None = None) -> None:
        if semilla is not None:
            self.semilla = int(semilla) % self.m
        self.x = self.semilla
        self.contador = 0

    # ------------------------------------------------------------------ #
    def cumple_hull_dobell(self) -> dict:
        """
        Teorema de Hull-Dobell: el LCG mixto (c != 0) tiene periodo completo m si
          1) mcd(c, m) = 1
          2) (a - 1) es divisible por todos los factores primos de m
          3) si 4 | m entonces 4 | (a - 1)
        """
        if self.m > 2 ** 40:
            primos = {2} if self.m & (self.m - 1) == 0 else _factores_primos(self.m)
        else:
            primos = _factores_primos(self.m)
        c1 = gcd(self.c, self.m) == 1
        c2 = all((self.a - 1) % p == 0 for p in primos)
        c3 = (self.m % 4 != 0) or ((self.a - 1) % 4 == 0)
        return {
            "mcd_c_m_es_1": c1,
            "a_menos_1_divisible_por_primos_de_m": c2,
            "regla_del_4": c3,
            "periodo_completo": c1 and c2 and c3,
            "factores_primos_m": sorted(primos),
        }

    def estado(self) -> dict:
        return {"a": self.a, "c": self.c, "m": self.m,
                "semilla": self.semilla, "x_actual": self.x,
                "numeros_generados": self.contador}

    def __repr__(self) -> str:
        return f"GeneradorLCG(a={self.a}, c={self.c}, m={self.m}, semilla={self.semilla})"
