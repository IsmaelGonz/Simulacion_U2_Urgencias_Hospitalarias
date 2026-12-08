"""
Gestor de tareas en segundo plano: el barrido Monte Carlo puede tardar, así
que se ejecuta en un hilo y la vista consulta el progreso cada segundo.

Responsable: INTEGRANTE 4.
"""
from __future__ import annotations

import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Tarea:
    id: str
    estado: str = "pendiente"          # pendiente | ejecutando | terminada | error
    hechas: int = 0
    total: int = 0
    resultado: Any = None
    error: str | None = None
    creada: float = field(default_factory=time.time)
    terminada: float | None = None

    def to_dict(self, incluir_resultado: bool = True) -> dict:
        d = {
            "id": self.id, "estado": self.estado,
            "hechas": self.hechas, "total": self.total,
            "progreso": (self.hechas / self.total) if self.total else 0.0,
            "error": self.error,
            "segundos": (self.terminada or time.time()) - self.creada,
        }
        if incluir_resultado and self.estado == "terminada":
            d["resultado"] = self.resultado
        return d


class GestorTareas:
    def __init__(self, max_guardadas: int = 20):
        self._tareas: dict[str, Tarea] = {}
        self._lock = threading.Lock()
        self._max = max_guardadas

    def lanzar(self, funcion: Callable[..., Any], *args, **kwargs) -> Tarea:
        """`funcion` recibe un argumento extra `progreso(hechas, total)`."""
        tarea = Tarea(id=uuid.uuid4().hex[:12])
        with self._lock:
            self._limpiar()
            self._tareas[tarea.id] = tarea

        def progreso(hechas: int, total: int) -> None:
            tarea.hechas, tarea.total = hechas, total

        def correr():
            tarea.estado = "ejecutando"
            try:
                tarea.resultado = funcion(*args, progreso=progreso, **kwargs)
                tarea.estado = "terminada"
            except Exception as exc:          # se informa a la vista
                tarea.error = f"{type(exc).__name__}: {exc}"
                tarea.estado = "error"
                traceback.print_exc()
            finally:
                tarea.terminada = time.time()

        threading.Thread(target=correr, daemon=True).start()
        return tarea

    def obtener(self, id_tarea: str) -> Tarea | None:
        with self._lock:
            return self._tareas.get(id_tarea)

    def _limpiar(self) -> None:
        if len(self._tareas) < self._max:
            return
        viejas = sorted(self._tareas.values(), key=lambda t: t.creada)
        for t in viejas[: len(self._tareas) - self._max + 1]:
            if t.estado in ("terminada", "error"):
                self._tareas.pop(t.id, None)


gestor = GestorTareas()
