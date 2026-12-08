"""
Entidades del modelo de eventos discretos: Paciente y Evento.

Responsable: INTEGRANTE 2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum


class TipoEvento(IntEnum):
    LLEGADA = 0          # llegada_paciente
    FIN_TRIAJE = 1       # fin_triaje
    FIN_ATENCION = 2     # fin_atencion (alta, libera camilla)


@dataclass(slots=True)
class Paciente:
    id: int
    t_llegada: float
    gravedad: int | None = None
    t_inicio_triaje: float | None = None
    t_fin_triaje: float | None = None
    t_ingreso_camilla: float | None = None
    t_alta: float | None = None
    enfermera: int | None = None
    camilla: int | None = None

    @property
    def espera_triaje(self) -> float | None:
        if self.t_inicio_triaje is None:
            return None
        return self.t_inicio_triaje - self.t_llegada

    @property
    def espera_pasillo(self) -> float | None:
        """W_q individual: t_ingreso_camilla - t_fin_triaje (Fórmula 9)."""
        if self.t_ingreso_camilla is None or self.t_fin_triaje is None:
            return None
        return self.t_ingreso_camilla - self.t_fin_triaje

    @property
    def los(self) -> float | None:
        """Tiempo total de permanencia (Length Of Stay)."""
        if self.t_alta is None:
            return None
        return self.t_alta - self.t_llegada


@dataclass(order=True, slots=True)
class Evento:
    tiempo: float
    secuencia: int                                   # desempate estable
    tipo: TipoEvento = field(compare=False)
    paciente: Paciente = field(compare=False)
