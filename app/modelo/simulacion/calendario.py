"""
Calendario (lista) de eventos futuros ordenado por tiempo: montículo binario.

Responsable: INTEGRANTE 2.
"""
from __future__ import annotations

import heapq
from itertools import count

from .entidades import Evento, Paciente, TipoEvento


class CalendarioEventos:
    def __init__(self):
        self._heap: list[Evento] = []
        self._seq = count()

    def programar(self, tiempo: float, tipo: TipoEvento, paciente: Paciente) -> Evento:
        ev = Evento(tiempo, next(self._seq), tipo, paciente)
        heapq.heappush(self._heap, ev)
        return ev

    def siguiente(self) -> Evento:
        """Extrae el evento más próximo (salto discreto del reloj)."""
        return heapq.heappop(self._heap)

    def proximo_tiempo(self) -> float | None:
        return self._heap[0].tiempo if self._heap else None

    def vacio(self) -> bool:
        return not self._heap

    def __len__(self) -> int:
        return len(self._heap)
