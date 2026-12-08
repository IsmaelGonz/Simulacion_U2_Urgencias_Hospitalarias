"""
Escenarios de demanda predefinidos para comparar la sala de urgencias:

    VACÍO   demanda baja (madrugada / día tranquilo entre semana)
    MEDIO   casi lleno: demanda normal con picos que a veces saturan
    LLENO   saturado: fin de semana con picos nocturnos fuertes

Cada escenario escala el perfil horario base de llegadas lambda(t) y fija el
factor de fin de semana y el día de inicio. Todo lo demás (camillas, triaje,
atención, semilla...) se toma de los parámetros que ya tenga el usuario, para
que la comparación sea "el mismo hospital frente a distinta demanda".

Responsable: INTEGRANTE 2 (motor de simulación).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .parametros import ParametrosSimulacion, TASAS_HORARIAS_DEFECTO


@dataclass(frozen=True)
class Escenario:
    clave: str
    nombre: str
    descripcion: str
    factor_demanda: float        # multiplica el perfil horario base
    factor_fin_semana: float     # multiplicador en noches de viernes y sábado
    dia_inicio: int              # 0 = lunes ... 6 = domingo

    def tasas(self) -> list[float]:
        return [round(t * self.factor_demanda, 3) for t in TASAS_HORARIAS_DEFECTO]

    def aplicar(self, base: ParametrosSimulacion) -> ParametrosSimulacion:
        """Devuelve una copia de `base` con la demanda de este escenario."""
        return base.copia(tasas_horarias=self.tasas(),
                          factor_fin_semana=self.factor_fin_semana,
                          dia_inicio=self.dia_inicio)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["tasas_horarias"] = self.tasas()
        d["pacientes_dia"] = round(sum(self.tasas()), 1)
        return d


ESCENARIOS: dict[str, Escenario] = {
    "vacio": Escenario(
        clave="vacio",
        nombre="Vacío",
        descripcion="Demanda baja de un día tranquilo entre semana: casi siempre hay camillas libres.",
        factor_demanda=0.55, factor_fin_semana=1.2, dia_inicio=1,
    ),
    "medio": Escenario(
        clave="medio",
        nombre="Casi lleno",
        descripcion="Demanda normal: la sala trabaja cerca de su capacidad y en los picos aparecen pacientes en pasillo.",
        factor_demanda=0.9, factor_fin_semana=1.5, dia_inicio=2,
    ),
    "lleno": Escenario(
        clave="lleno",
        nombre="Lleno",
        descripcion="Fin de semana con demanda alta y noches muy cargadas: camillas llenas y pasillo ocupado gran parte del tiempo.",
        factor_demanda=1.15, factor_fin_semana=1.8, dia_inicio=4,
    ),
}


def obtener(clave: str) -> Escenario:
    try:
        return ESCENARIOS[clave]
    except KeyError:
        raise ValueError(f"Escenario desconocido: {clave}. Opciones: {', '.join(ESCENARIOS)}")


def listar() -> list[dict]:
    return [e.to_dict() for e in ESCENARIOS.values()]
