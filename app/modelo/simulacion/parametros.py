"""
Parámetros de entrada del modelo (Tablas 2 y 3 del informe).

Unidad de tiempo del simulador: HORAS.

Responsable: INTEGRANTE 2 (motor de simulación).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, fields

# Perfil típico de llegadas (pacientes/hora) para cada hora del día 0..23
TASAS_HORARIAS_DEFECTO = [
    3.0, 2.5, 2.2, 2.0, 2.0, 2.2, 3.0, 4.5, 6.0, 7.5, 8.5, 8.8,
    8.5, 8.0, 7.8, 7.6, 7.8, 8.2, 8.5, 8.2, 7.5, 6.5, 5.0, 4.0,
]

# Probabilidad de cada nivel de gravedad ESI 1 (crítico) .. 5 (leve)
PROB_GRAVEDAD_DEFECTO = [0.03, 0.12, 0.35, 0.35, 0.15]

DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


@dataclass
class ParametrosSimulacion:
    # --- capacidad ---------------------------------------------------- #
    camillas: int = 16                  # C: camillas de observación
    enfermeras_triaje: int = 2          # servidores de triaje en paralelo

    # --- horizonte ------------------------------------------------------ #
    dias: int = 1                      # días totales por réplica
    calentamiento_h: float = 4.0       # warm-up descartado (horas)
    dia_inicio: int = 0                 # 0 = lunes

    # --- llegadas: Poisson no homogéneo lambda(t) ----------------------- #
    tasas_horarias: list[float] = field(default_factory=lambda: list(TASAS_HORARIAS_DEFECTO))
    factor_fin_semana: float = 1.6      # multiplicador en noches de viernes y sábado
    hora_inicio_noche: int = 20
    hora_fin_noche: int = 6

    # --- triaje: Triangular(a, m, b) por transformada inversa por tramos -- #
    #     (protocolo, paso 03). Alternativa: Exponencial(mu) (Fórmula 4).
    triaje_modelo: str = "triangular"
    triaje_mu: float = 7.2              # solo si triaje_modelo = "exponencial"
    triaje_a: float = 3 / 60
    triaje_m: float = 7 / 60
    triaje_b: float = 15 / 60

    # --- atención ~ Erlang(k, mu) --------------------------------------- #
    erlang_k: int = 3
    erlang_mu: float = 1.5              # tasa por fase (1/h): media = k/mu = 2 h

    # --- gravedad y política de cola ------------------------------------ #
    prob_gravedad: list[float] = field(default_factory=lambda: list(PROB_GRAVEDAD_DEFECTO))
    prioridad_por_gravedad: bool = True   # cola del pasillo por gravedad ESI 1..5 (False = FIFO)

    # --- generador ------------------------------------------------------- #
    semilla: int = 12345
    lcg_a: int = 1664525
    lcg_c: int = 1013904223
    lcg_m: int = 2 ** 32

    # ------------------------------------------------------------------ #
    @property
    def horizonte_h(self) -> float:
        return self.dias * 24.0

    @property
    def media_atencion_h(self) -> float:
        return self.erlang_k / self.erlang_mu

    def validar(self) -> list[str]:
        errores = []
        if self.camillas < 1:
            errores.append("Debe existir al menos 1 camilla")
        if self.enfermeras_triaje < 1:
            errores.append("Debe existir al menos 1 enfermera de triaje")
        if self.dias < 1:
            errores.append("El horizonte debe ser de al menos 1 día")
        if not 0 <= self.calentamiento_h < self.horizonte_h:
            errores.append("El calentamiento debe ser menor que la duración total")
        if len(self.tasas_horarias) != 24:
            errores.append("Se requieren 24 tasas horarias")
        elif any(t < 0 for t in self.tasas_horarias) or max(self.tasas_horarias) <= 0:
            errores.append("Las tasas horarias deben ser >= 0 y al menos una > 0")
        if self.factor_fin_semana <= 0:
            errores.append("El factor de fin de semana debe ser > 0")
        if not (0 <= self.triaje_a <= self.triaje_m <= self.triaje_b) or self.triaje_a == self.triaje_b:
            errores.append("Triaje: se requiere 0 <= a <= m <= b y a < b")
        if self.triaje_mu <= 0 or self.triaje_modelo not in ("exponencial", "triangular"):
            errores.append("Triaje: tasa positiva y modelo válido")
        if self.erlang_k < 1 or self.erlang_k > 20:
            errores.append("Erlang: k debe estar entre 1 y 20")
        if self.erlang_mu <= 0:
            errores.append("Erlang: mu debe ser > 0")
        if len(self.prob_gravedad) != 5 or any(p < 0 for p in self.prob_gravedad) \
                or sum(self.prob_gravedad) <= 0:
            errores.append("Se requieren 5 probabilidades de gravedad no negativas")
        if not 0 <= self.dia_inicio <= 6:
            errores.append("dia_inicio debe estar entre 0 (lunes) y 6 (domingo)")
        return errores

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, datos: dict) -> "ParametrosSimulacion":
        nombres = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in datos.items() if k in nombres})

    def copia(self, **cambios) -> "ParametrosSimulacion":
        d = self.to_dict()
        d.update(cambios)
        return ParametrosSimulacion.from_dict(d)
