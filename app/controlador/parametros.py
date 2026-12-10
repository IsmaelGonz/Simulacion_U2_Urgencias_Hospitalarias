"""
Traducción y validación de los datos que llegan desde la vista (JSON)
a los objetos del modelo.

Responsable: INTEGRANTE 4.
"""
from __future__ import annotations

from math import isfinite

from app.modelo.montecarlo.criterio import MetasServicio
from app.modelo.simulacion.escenarios import listar as listar_escenarios
from app.modelo.simulacion.parametros import ParametrosSimulacion


class ErrorValidacion(ValueError):
    """Se convierte en una respuesta HTTP 400 con la lista de errores."""

    def __init__(self, errores: list[str] | str):
        self.errores = [errores] if isinstance(errores, str) else list(errores)
        super().__init__("; ".join(self.errores))


def _num(datos: dict, clave: str, tipo=float, defecto=None, minimo=None, maximo=None):
    valor = datos.get(clave, defecto)
    if valor is None or valor == "":
        if defecto is None:
            raise ErrorValidacion(f"Falta el parámetro '{clave}'")
        valor = defecto
    try:
        valor = tipo(valor)
    except (TypeError, ValueError):
        raise ErrorValidacion(f"'{clave}' debe ser numérico")
    if not isfinite(valor):
        raise ErrorValidacion(f"'{clave}' debe ser finito")
    if minimo is not None and valor < minimo:
        raise ErrorValidacion(f"'{clave}' debe ser >= {minimo}")
    if maximo is not None and valor > maximo:
        raise ErrorValidacion(f"'{clave}' debe ser <= {maximo}")
    return valor


def _lista(datos: dict, clave: str, defecto: list, largo: int) -> list[float]:
    valor = datos.get(clave, defecto)
    if isinstance(valor, str):
        valor = [v for v in valor.replace(";", ",").split(",") if v.strip()]
    try:
        valor = [float(v) for v in valor]
    except (TypeError, ValueError):
        raise ErrorValidacion(f"'{clave}' debe ser una lista de números")
    if any(not isfinite(v) for v in valor):
        raise ErrorValidacion(f"'{clave}' debe contener valores finitos")
    if len(valor) != largo:
        raise ErrorValidacion(f"'{clave}' debe tener {largo} valores")
    return valor


def construir_parametros(datos: dict, max_dias: int) -> ParametrosSimulacion:
    """Los tiempos de triaje llegan en MINUTOS desde la vista y se pasan a horas."""
    base = ParametrosSimulacion()
    p = ParametrosSimulacion(
        camillas=_num(datos, "camillas", int, base.camillas, 1, 200),
        enfermeras_triaje=_num(datos, "enfermeras_triaje", int, base.enfermeras_triaje, 1, 20),
        dias=_num(datos, "dias", int, base.dias, 1, max_dias),
        calentamiento_h=_num(datos, "calentamiento_h", float, base.calentamiento_h, 0, 24 * 14),
        dia_inicio=_num(datos, "dia_inicio", int, base.dia_inicio, 0, 6),
        tasas_horarias=_lista(datos, "tasas_horarias", base.tasas_horarias, 24),
        factor_fin_semana=_num(datos, "factor_fin_semana", float, base.factor_fin_semana, 0.1, 10),
        triaje_mu=_num(datos, "triaje_mu", float, base.triaje_mu, 0.01, 100),
        triaje_modelo=datos.get("triaje_modelo", base.triaje_modelo),
        triaje_a=_num(datos, "triaje_a_min", float, base.triaje_a * 60, 0, 600) / 60,
        triaje_m=_num(datos, "triaje_m_min", float, base.triaje_m * 60, 0, 600) / 60,
        triaje_b=_num(datos, "triaje_b_min", float, base.triaje_b * 60, 0, 600) / 60,
        erlang_k=_num(datos, "erlang_k", int, base.erlang_k, 1, 20),
        erlang_mu=_num(datos, "erlang_mu", float, base.erlang_mu, 0.01, 100),
        prob_gravedad=_lista(datos, "prob_gravedad", base.prob_gravedad, 5),
        prioridad_por_gravedad=bool(datos.get("prioridad_por_gravedad", True)),
        semilla=_num(datos, "semilla", int, base.semilla, 0),
        lcg_a=_num(datos, "lcg_a", int, base.lcg_a, 1),
        lcg_c=_num(datos, "lcg_c", int, base.lcg_c, 0),
        lcg_m=_num(datos, "lcg_m", int, base.lcg_m, 2),
    )
    if not (0 < p.lcg_a < p.lcg_m and 0 < p.lcg_c < p.lcg_m):
        raise ErrorValidacion("LCG mixto: se requiere 0 < a,c < m")
    if max(p.tasas_horarias) > 100 or p.factor_fin_semana * max(p.tasas_horarias) > 300:
        raise ErrorValidacion("Demanda demasiado alta para la simulación local")
    errores = p.validar()
    if errores:
        raise ErrorValidacion(errores)
    return p


def construir_metas(datos: dict) -> MetasServicio:
    """Metas de servicio para elegir C*. La saturación llega en % desde la vista."""
    base = MetasServicio()
    m = MetasServicio(
        psat_max=_num(datos, "psat_max_pct", float, base.psat_max * 100, 0.1, 100) / 100,
        wq_max_min=_num(datos, "wq_max_min", float, base.wq_max_min, 0.01, 10_000),
        lq_max=_num(datos, "lq_max", float, base.lq_max, 0.01, 10_000),
    )
    errores = m.validar()
    if errores:
        raise ErrorValidacion(errores)
    return m


def construir_barrido(datos: dict, max_replicas: int, max_escenarios: int,
                      max_tareas: int) -> dict:
    c_min = _num(datos, "c_min", int, 14, 1, 200)
    c_max = _num(datos, "c_max", int, 24, 1, 200)
    paso = _num(datos, "paso", int, 1, 1, 50)
    replicas = _num(datos, "replicas", int, 100, 2, max_replicas)
    if c_max < c_min:
        raise ErrorValidacion("C_max debe ser mayor o igual que C_min")
    escenarios = len(range(c_min, c_max + 1, paso))
    if escenarios > max_escenarios:
        raise ErrorValidacion(f"Máximo {max_escenarios} escenarios por barrido")
    if escenarios * replicas > max_tareas:
        raise ErrorValidacion(f"Escenarios x réplicas no puede superar {max_tareas}")
    return {"c_min": c_min, "c_max": c_max, "paso": paso, "replicas": replicas}


def parametros_por_defecto() -> dict:
    """Valores iniciales que la vista muestra en el formulario."""
    p, m = ParametrosSimulacion(), MetasServicio()
    d = p.to_dict()
    d.update({
        "triaje_a_min": round(p.triaje_a * 60, 2),
        "triaje_m_min": round(p.triaje_m * 60, 2),
        "triaje_b_min": round(p.triaje_b * 60, 2),
        "dia_inicio": 4,                    # viernes: la animación muestra el pico de fin de semana
        "c_min": 14, "c_max": 24, "paso": 1, "replicas": 100,
        "n_lcg": 10_000, "k_chi": 10, "alfa": 0.05,
    })
    d.update({"psat_max_pct": m.psat_max * 100, "wq_max_min": m.wq_max_min, "lq_max": m.lq_max})
    d["escenarios"] = listar_escenarios()
    return d
