"""Pruebas de Monte Carlo, estadística y criterio de capacidad óptima (INTEGRANTE 3)."""
import pytest

from app.modelo.montecarlo import (MetasServicio, barrido_camillas, elegir_optimo,
                                   intervalo_confianza, resumen_caja, resumir)
from app.modelo.montecarlo.estadistica import percentil
from app.modelo.simulacion import ParametrosSimulacion


def test_ic_contiene_media():
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    lo, hi, h = intervalo_confianza(xs)
    assert lo < 3.0 < hi
    # t_{0.975,4} = 2.776; s = 1.5811 -> h = 1.963
    assert h == pytest.approx(1.963, abs=1e-3)


def test_percentiles_y_caja():
    xs = list(range(1, 11))
    assert percentil(xs, 0.5) == pytest.approx(5.5)
    caja = resumen_caja(xs + [100])
    assert 100 in caja["atipicos"]


def test_resumir_varianza_muestral():
    assert resumir([2.0, 4.0])["varianza"] == pytest.approx(2.0)


def _kpis(psat, wq_h, lq):
    return {"psat": {"media": psat}, "wq": {"media": wq_h}, "lq": {"media": lq}}


def test_metas_evaluar():
    m = MetasServicio(psat_max=0.10, wq_max_min=5, lq_max=0.5)
    assert m.evaluar(_kpis(0.08, 4 / 60, 0.3))["todas"]
    r = m.evaluar(_kpis(0.20, 4 / 60, 0.3))
    assert not r["todas"] and not r["psat"] and r["wq"] and r["lq"]
    assert MetasServicio(psat_max=0).validar()


def test_elegir_optimo_es_la_menor_que_cumple():
    esc = [{"camillas": c, "metas": {"todas": ok}} for c, ok in ((18, False), (19, True), (20, True))]
    assert elegir_optimo(esc)["camillas"] == 19
    assert elegir_optimo([{"camillas": 5, "metas": {"todas": False}}]) is None


def test_barrido_y_optimo():
    p = ParametrosSimulacion(dias=5, calentamiento_h=12)
    r = barrido_camillas(p, 16, 20, n_replicas=4, workers=1, paso=2)
    assert [e["camillas"] for e in r["escenarios"]] == [16, 18, 20]
    assert r["optimo"] in (16, 18, 20, None)
    assert all("todas" in e["metas"] for e in r["escenarios"])
    wq = [e["kpis"]["wq"]["media"] for e in r["escenarios"]]
    assert wq[0] >= wq[-1]


def test_numeros_aleatorios_comunes():
    p = ParametrosSimulacion(dias=3)
    a = barrido_camillas(p, 18, 18, 3, workers=1)
    b = barrido_camillas(p, 18, 18, 3, workers=1)
    assert a["semillas"] == b["semillas"]
    assert a["escenarios"][0]["kpis"]["wq"] == b["escenarios"][0]["kpis"]["wq"]


def test_progreso_reporta_total():
    llamadas = []
    barrido_camillas(ParametrosSimulacion(dias=2), 18, 19, 2, workers=1,
                     progreso=lambda h, t: llamadas.append((h, t)))
    assert llamadas[-1] == (4, 4)


def test_comparar_escenarios():
    from app.modelo.montecarlo import comparar_escenarios
    from app.modelo.simulacion.escenarios import ESCENARIOS
    r = comparar_escenarios(ParametrosSimulacion(dias=3), list(ESCENARIOS.values()), 3, workers=1)
    assert [e["clave"] for e in r["escenarios"]] == ["vacio", "medio", "lleno"]
    wq = [e["kpis"]["wq"]["media"] for e in r["escenarios"]]
    assert wq[0] <= wq[2]


def test_sin_capacidad_que_cumpla():
    r = barrido_camillas(ParametrosSimulacion(dias=2, calentamiento_h=4), 6, 8, 3, workers=1)
    assert r["optimo"] is None
    assert "Ninguna capacidad" in r["recomendacion"]


def test_escenario_base_del_informe():
    """Tabla 4 del informe: 24 h, 4 h de calentamiento, 100 réplicas, C = 14..24."""
    p = ParametrosSimulacion(dias=1, calentamiento_h=4)
    r = barrido_camillas(p, 14, 24, 100, workers=1)
    k14 = r["escenarios"][0]["kpis"]
    assert k14["psat"]["media"] == pytest.approx(0.6238, abs=1e-4)
    assert k14["wq"]["media"] * 60 == pytest.approx(42.24, abs=0.01)
    assert r["optimo"] == 21
