"""
Colas del sistema.

- ColaFIFO: espera de triaje (orden de llegada).
- ColaPrioridad: pasillo; primero la gravedad más alta (ESI 1) y, a igual
  gravedad, quien terminó triaje antes (FIFO dentro de la categoría).

Ambas exponen la misma interfaz para que el motor pueda usar cualquiera.

Responsable: INTEGRANTE 2.
"""
from __future__ import annotations

import heapq
from collections import deque
from itertools import count

from .entidades import Paciente


class ColaFIFO:
    def __init__(self):
        self._q: deque[Paciente] = deque()

    def agregar(self, p: Paciente) -> None:
        self._q.append(p)

    def extraer(self) -> Paciente:
        return self._q.popleft()

    def elementos(self) -> list[Paciente]:
        return list(self._q)

    def __len__(self) -> int:
        return len(self._q)


class ColaPrioridad:
    def __init__(self):
        self._heap: list[tuple[int, float, int, Paciente]] = []
        self._seq = count()

    def agregar(self, p: Paciente) -> None:
        gravedad = p.gravedad if p.gravedad is not None else 5
        heapq.heappush(self._heap, (gravedad, p.t_fin_triaje or 0.0, next(self._seq), p))

    def extraer(self) -> Paciente:
        return heapq.heappop(self._heap)[-1]

    def elementos(self) -> list[Paciente]:
        return [e[-1] for e in sorted(self._heap)]

    def __len__(self) -> int:
        return len(self._heap)
