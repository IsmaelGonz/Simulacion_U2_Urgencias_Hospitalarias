"""
Validación de las variables aleatorias (Evaluación 1 del proyecto).

Genera muestras con el LCG y las compara con la distribución teórica:
histograma empírico (densidad) vs. curva teórica, y media/varianza
muestral vs. teórica. Lo consume la vista "Distribuciones".

Responsable: INTEGRANTE 1.
"""
from __future__ import annotations

from .lcg import GeneradorLCG
from . import distribuciones as d
from .chi_cuadrado import prueba_chi_cuadrado


def _media_var(xs: list[float]) -> tuple[float, float]:
    n = len(xs)
    media = sum(xs) / n
    var = sum((x - media) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return media, var


def _histograma_densidad(xs: list[float], bins: int, lo: float, hi: float) -> dict:
    ancho = (hi - lo) / bins
    cuentas = [0] * bins
    for x in xs:
        i = int((x - lo) / ancho)
        if 0 <= i < bins:
            cuentas[i] += 1
        elif i == bins:
            cuentas[-1] += 1
    n = len(xs)
    centros = [lo + (i + 0.5) * ancho for i in range(bins)]
    densidad = [c / (n * ancho) for c in cuentas]
    return {"centros": centros, "densidad": densidad, "ancho": ancho,
            "cuentas": cuentas}


def validar_lcg(semilla: int, a: int, c: int, m: int, n: int = 10_000,
                k: int = 10, alfa: float = 0.05) -> dict:
    gen = GeneradorLCG(semilla, a, c, m)
    muestras = gen.generar(n)
    chi = prueba_chi_cuadrado(muestras, k, alfa).to_dict()
    pares = [[muestras[i], muestras[i + 1]] for i in range(min(n - 1, 2000))]
    media, var = _media_var(muestras)
    return {
        "chi_cuadrado": chi,
        "hull_dobell": gen.cumple_hull_dobell(),
        "primeros": muestras[:20],
        "pares": pares,
        "media": media, "varianza": var,
        "media_teorica": 0.5, "varianza_teorica": 1 / 12,
    }


def validar_distribuciones(semilla: int, n: int, *, tasa: float,
                           tri_a: float, tri_m: float, tri_b: float,
                           k: int, mu: float, prob_gravedad: list[float],
                           a: int, c: int, m: int, tri_mu: float = 7.2,
                           tri_modelo: str = "exponencial") -> dict:
    gen = GeneradorLCG(semilla, a, c, m)
    salida: dict = {}

    # Exponencial: tiempo entre llegadas (horas -> se muestran en minutos)
    xs = [d.exponencial(gen, tasa) * 60 for _ in range(n)]
    hi = 5 * 60 / tasa
    h = _histograma_densidad(xs, 30, 0, hi)
    salida["exponencial"] = _empaquetar(
        "Tiempo entre llegadas ~ Exponencial", "min", xs, h,
        [d.pdf_exponencial(x / 60, tasa) / 60 for x in h["centros"]],
        {"media": 60 / tasa, "varianza": 3600 / tasa ** 2})

    # Triaje: misma distribución que la corrida de simulación.
    if tri_modelo == "triangular":
        xs = [d.triangular(gen, tri_a, tri_m, tri_b) * 60 for _ in range(n)]
        h = _histograma_densidad(xs, 30, tri_a * 60, tri_b * 60)
        teo = d.momentos_teoricos("triangular", a=tri_a, m=tri_m, b=tri_b)
        salida["triaje"] = _empaquetar("Triaje ~ Triangular", "min", xs, h,
            [d.pdf_triangular(x / 60, tri_a, tri_m, tri_b) / 60 for x in h["centros"]],
            {"media": teo["media"] * 60, "varianza": teo["varianza"] * 3600})
    else:
        xs = [d.exponencial(gen, tri_mu) * 60 for _ in range(n)]
        h = _histograma_densidad(xs, 30, 0, 5 * 60 / tri_mu)
        salida["triaje"] = _empaquetar("Triaje ~ Exponencial", "min", xs, h,
            [d.pdf_exponencial(x / 60, tri_mu) / 60 for x in h["centros"]],
            {"media": 60 / tri_mu, "varianza": 3600 / tri_mu ** 2})

    # Erlang: atención (horas)
    xs = [d.erlang(gen, k, mu) for _ in range(n)]
    teo = d.momentos_teoricos("erlang", k=k, mu=mu)
    hi = teo["media"] + 4 * teo["varianza"] ** 0.5
    h = _histograma_densidad(xs, 30, 0, hi)
    salida["erlang"] = _empaquetar(
        f"Tiempo de atención ~ Erlang(k={k}, mu={mu})", "h", xs, h,
        [d.pdf_erlang(x, k, mu) for x in h["centros"]], teo)

    # Poisson: llegadas por hora
    xs = [d.poisson(gen, tasa) for _ in range(n)]
    top = int(tasa + 4 * tasa ** 0.5) + 2
    cuentas = [0] * (top + 1)
    for x in xs:
        if x <= top:
            cuentas[x] += 1
    media, var = _media_var([float(x) for x in xs])
    salida["poisson"] = {
        "titulo": f"Llegadas por hora ~ Poisson(lambda={tasa})", "unidad": "pacientes",
        "centros": list(range(top + 1)),
        "densidad": [c / n for c in cuentas],
        "teorica": [d.pmf_poisson(i, tasa) for i in range(top + 1)],
        "media": media, "varianza": var,
        "media_teorica": tasa, "varianza_teorica": tasa, "discreta": True,
    }

    # Gravedad discreta 1..5
    valores = [1, 2, 3, 4, 5]
    xs = [d.discreta(gen, valores, prob_gravedad) for _ in range(n)]
    total = sum(prob_gravedad)
    media, var = _media_var([float(x) for x in xs])
    mt = sum(v * p / total for v, p in zip(valores, prob_gravedad))
    vt = sum((v - mt) ** 2 * p / total for v, p in zip(valores, prob_gravedad))
    salida["gravedad"] = {
        "titulo": "Gravedad (ESI 1-5) ~ Discreta", "unidad": "nivel",
        "centros": valores,
        "densidad": [xs.count(v) / n for v in valores],
        "teorica": [p / total for p in prob_gravedad],
        "media": media, "varianza": var,
        "media_teorica": mt, "varianza_teorica": vt, "discreta": True,
    }
    return salida


def _empaquetar(titulo, unidad, xs, h, teorica, teo) -> dict:
    media, var = _media_var(xs)
    return {
        "titulo": titulo, "unidad": unidad,
        "centros": h["centros"], "densidad": h["densidad"], "teorica": teorica,
        "media": media, "varianza": var,
        "media_teorica": teo["media"], "varianza_teorica": teo["varianza"],
        "discreta": False,
    }
