"""Pruebas del módulo de números aleatorios (INTEGRANTE 1)."""
import pytest

from app.modelo.aleatorios import GeneradorLCG, prueba_chi_cuadrado
from app.modelo.aleatorios import distribuciones as d


def test_lcg_es_reproducible():
    g1, g2 = GeneradorLCG(42), GeneradorLCG(42)
    assert g1.generar(100) == g2.generar(100)


def test_lcg_formula_manual():
    g = GeneradorLCG(semilla=7, a=5, c=3, m=16)
    # X1 = (5*7+3) mod 16 = 38 mod 16 = 6
    assert g.siguiente_entero() == 6
    # X2 = (5*6+3) mod 16 = 33 mod 16 = 1
    assert g.siguiente_entero() == 1


def test_lcg_rango():
    g = GeneradorLCG(1)
    assert all(0 <= u < 1 for u in g.generar(5000))


def test_hull_dobell():
    assert GeneradorLCG().cumple_hull_dobell()["periodo_completo"]
    assert not GeneradorLCG(a=4, c=2, m=16).cumple_hull_dobell()["periodo_completo"]


def test_periodo_completo_m16():
    g = GeneradorLCG(semilla=0, a=5, c=3, m=16)
    vistos = {g.siguiente_entero() for _ in range(16)}
    assert len(vistos) == 16


def test_chi_cuadrado_acepta_uniformidad():
    r = prueba_chi_cuadrado(GeneradorLCG(2024).generar(10_000), k=10)
    assert r.acepta_h0
    assert sum(r.observadas) == 10_000


def test_chi_cuadrado_rechaza_no_uniforme():
    r = prueba_chi_cuadrado([0.05] * 1000, k=10)
    assert not r.acepta_h0


def _media(xs):
    return sum(xs) / len(xs)


def test_exponencial_media():
    g = GeneradorLCG(3)
    assert _media([d.exponencial(g, 4.0) for _ in range(20_000)]) == pytest.approx(0.25, rel=0.05)


def test_triangular_rango_y_media():
    g = GeneradorLCG(5)
    xs = [d.triangular(g, 1, 2, 6) for _ in range(20_000)]
    assert min(xs) >= 1 and max(xs) <= 6
    assert _media(xs) == pytest.approx(3.0, rel=0.03)


def test_erlang_media():
    g = GeneradorLCG(9)
    assert _media([d.erlang(g, 3, 2.0) for _ in range(20_000)]) == pytest.approx(1.5, rel=0.04)


def test_poisson_media():
    g = GeneradorLCG(11)
    assert _media([d.poisson(g, 6.0) for _ in range(20_000)]) == pytest.approx(6.0, rel=0.04)


def test_discreta_frecuencias():
    g = GeneradorLCG(13)
    xs = [d.discreta(g, [1, 2], [0.2, 0.8]) for _ in range(10_000)]
    assert xs.count(1) / len(xs) == pytest.approx(0.2, abs=0.02)


def test_nhpp_respeta_tasa():
    g = GeneradorLCG(17)
    t, n = 0.0, 0
    while True:
        t = d.siguiente_llegada_nhpp(g, t, lambda _t: 5.0, 10.0)
        if t > 1000:
            break
        n += 1
    assert n / 1000 == pytest.approx(5.0, rel=0.05)
