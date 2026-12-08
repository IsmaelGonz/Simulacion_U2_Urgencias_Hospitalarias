"""
Motor de Simulación de Eventos Discretos (DES) de la sala de urgencias.

Flujo de un paciente:
    llegada -> [cola de triaje FIFO] -> triaje (Triangular; opcional Exponencial) -> gravedad 1..5
            -> camilla libre?  sí: atención (Erlang-k, k fases exponenciales) -> alta
                               no: pasillo = COLA CON PRIORIDAD por gravedad (ESI 1 primero,
                                   FIFO dentro de cada nivel) ... -> camilla

Eventos: LLEGADA, FIN_TRIAJE, FIN_ATENCION (Etapa 6 del informe).
Reglas: Fórmula 6 (asignación inmediata si S(t) < C, si no retención en pasillo)
        Fórmula 7 (conservación de flujo en el pasillo).
KPIs:   Fórmula 8 (P_sat), Fórmula 9 (W_q, L_q).

Responsable: INTEGRANTE 2.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass, field, asdict

from ..aleatorios.lcg import GeneradorLCG
from ..aleatorios import distribuciones as dist
from .calendario import CalendarioEventos
from .colas import ColaFIFO, ColaPrioridad
from .demanda import PerfilDemanda
from .entidades import Paciente, TipoEvento
from .parametros import ParametrosSimulacion

# Códigos compactos de la traza para la animación
TR_LLEGADA = "L"        # llega y se forma en la cola de triaje
TR_INICIO_TRIAJE = "T"  # entra a un puesto de triaje (extra = enfermera)
TR_FIN_TRIAJE = "F"     # termina triaje (extra = gravedad)
TR_PASILLO = "P"        # no hay camilla: se queda en pasillo
TR_CAMILLA = "C"        # ingresa a camilla (extra = n° de camilla)
TR_RECEPCION = "R"  # registro visual instantáneo
TR_COLA = "Q"       # espera de triaje
TR_FASE = "M"       # fase Erlang (extra = número de fase, desde 1)
TR_ALTA = "A"           # alta: libera la camilla


@dataclass
class ResultadoReplica:
    camillas: int
    horas_medidas: float
    llegadas: int
    atendidos: int                 # pacientes que obtuvieron camilla
    altas: int
    pendientes_pasillo: int        # siguen en pasillo al final del horizonte
    psat: float                    # P_sat: fracción del tiempo con S(t) = C
    wq: float                      # W_q medio en pasillo (h)
    var_wq: float                  # varianza de las esperas individuales
    wq_max: float
    prob_esperar: float            # fracción de pacientes que esperaron en pasillo
    lq: float                      # L_q promedio temporal (integral)
    lq_little: float               # L_q = lambda * W_q (comprobación de Little)
    los: float                     # tiempo total de permanencia medio (h)
    espera_triaje: float           # espera media antes de triaje (h)
    utilizacion: float             # S medio / C
    ocupacion_media: float         # S medio
    cola_max: int
    wq_por_gravedad: dict = field(default_factory=dict)
    n_por_gravedad: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class SimuladorUrgencias:
    def __init__(self, params: ParametrosSimulacion,
                 generador: GeneradorLCG | None = None,
                 registrar_traza: bool = False,
                 horas_traza: float | None = None):
        errores = params.validar()
        if errores:
            raise ValueError("; ".join(errores))
        self.p = params
        self.gen = generador or GeneradorLCG(params.semilla, params.lcg_a,
                                             params.lcg_c, params.lcg_m)
        self.demanda = PerfilDemanda(params)
        self.registrar = registrar_traza
        self.horas_traza = horas_traza if horas_traza is not None else params.horizonte_h

        self.traza: list[list] = []
        self.serie: list[list] = []          # [t, S, Q, N_triaje]
        self.pacientes: list[Paciente] = []

    # ================================================================= #
    def ejecutar(self) -> ResultadoReplica:
        p, gen = self.p, self.gen
        H = p.horizonte_h
        W = p.calentamiento_h
        C = p.camillas
        E = p.enfermeras_triaje
        cal = CalendarioEventos()
        cola_triaje = ColaFIFO()
        pasillo = ColaPrioridad() if p.prioridad_por_gravedad else ColaFIFO()
        enfermeras_libres = list(range(E))
        camillas_libres = list(range(C))
        heapq.heapify(enfermeras_libres)
        heapq.heapify(camillas_libres)
        tasa, tasa_max = self.demanda.tasa, self.demanda.tasa_max
        tri = (p.triaje_a, p.triaje_m, p.triaje_b)
        k, mu = p.erlang_k, p.erlang_mu
        niveles, probs = [1, 2, 3, 4, 5], p.prob_gravedad
        registrar = self.registrar
        traza, horas_traza = self.traza, self.horas_traza

        # acumuladores (solo después del calentamiento)
        st = {"t": 0.0, "area_s": 0.0, "area_q": 0.0, "t_sat": 0.0}
        ocupadas = 0
        cola_max = 0
        n_llegadas = 0
        esperas_wq: list[float] = []
        esperas_tri: list[float] = []
        los_lista: list[float] = []
        wq_g = {g: 0.0 for g in niveles}
        n_g = {g: 0 for g in niveles}
        n_altas = 0

        def avanzar(t: float) -> None:
            nonlocal cola_max
            a = st["t"] if st["t"] > W else W
            b = t if t < H else H
            if b > a:
                dt = b - a
                cola_max = max(cola_max, len(pasillo))
                st["area_s"] += ocupadas * dt
                st["area_q"] += len(pasillo) * dt
                if ocupadas >= C:
                    st["t_sat"] += dt
            st["t"] = t

        def anotar(t, codigo, pid, extra=None):
            if registrar and t <= horas_traza:
                traza.append([t, codigo, pid, extra])

        def muestrear(t):
            if registrar and t <= horas_traza:
                en_tri = len(cola_triaje) + (E - len(enfermeras_libres))
                self.serie.append([round(t, 4), ocupadas, len(pasillo), en_tri])

        def iniciar_triaje(t: float, pac: Paciente) -> None:
            enf = heapq.heappop(enfermeras_libres)
            pac.enfermera = enf
            pac.t_inicio_triaje = t
            anotar(t, TR_INICIO_TRIAJE, pac.id, enf)
            duracion = (dist.exponencial(gen, p.triaje_mu) if p.triaje_modelo == "exponencial"
                        else dist.triangular(gen, *tri))
            cal.programar(t + duracion, TipoEvento.FIN_TRIAJE, pac)

        def asignar_camilla(t: float, pac: Paciente) -> None:
            nonlocal ocupadas
            cama = heapq.heappop(camillas_libres)
            ocupadas += 1
            pac.camilla = cama
            pac.t_ingreso_camilla = t
            anotar(t, TR_CAMILLA, pac.id, cama)
            if pac.t_fin_triaje >= W:
                w = t - pac.t_fin_triaje
                esperas_wq.append(w)
                wq_g[pac.gravedad] += w
                n_g[pac.gravedad] += 1
            fin = t
            for fase in range(1, k + 1):
                anotar(fin, TR_FASE, pac.id, fase)
                fin += dist.exponencial(gen, mu)
            cal.programar(fin, TipoEvento.FIN_ATENCION, pac)

        # primera llegada
        siguiente_id = 0
        t0 = dist.siguiente_llegada_nhpp(gen, 0.0, tasa, tasa_max)
        if t0 < H:
            cal.programar(t0, TipoEvento.LLEGADA, Paciente(siguiente_id, t0))
            siguiente_id += 1
        muestrear(0.0)

        while not cal.vacio():
            ev = cal.siguiente()
            t = ev.tiempo
            if t > H:
                break
            avanzar(t)
            pac = ev.paciente

            if ev.tipo == TipoEvento.LLEGADA:
                if t >= W:
                    n_llegadas += 1
                if registrar and t <= horas_traza:
                    self.pacientes.append(pac)
                anotar(t, TR_LLEGADA, pac.id)
                anotar(t, TR_RECEPCION, pac.id)
                anotar(t, TR_COLA, pac.id)
                # programar la siguiente llegada (NHPP por adelgazamiento)
                tn = dist.siguiente_llegada_nhpp(gen, t, tasa, tasa_max)
                if tn < H:
                    cal.programar(tn, TipoEvento.LLEGADA, Paciente(siguiente_id, tn))
                    siguiente_id += 1
                if enfermeras_libres:
                    iniciar_triaje(t, pac)
                else:
                    cola_triaje.agregar(pac)

            elif ev.tipo == TipoEvento.FIN_TRIAJE:
                pac.t_fin_triaje = t
                pac.gravedad = dist.discreta(gen, niveles, probs)
                anotar(t, TR_FIN_TRIAJE, pac.id, pac.gravedad)
                if pac.t_llegada >= W:
                    esperas_tri.append(pac.t_inicio_triaje - pac.t_llegada)
                heapq.heappush(enfermeras_libres, pac.enfermera)
                if cola_triaje:
                    iniciar_triaje(t, cola_triaje.extraer())
                # Fórmula 6: asignación inmediata o retención en pasillo
                if ocupadas < C:
                    asignar_camilla(t, pac)
                else:
                    pasillo.agregar(pac)
                    anotar(t, TR_PASILLO, pac.id, pac.gravedad)
                    if t >= W and len(pasillo) > cola_max:
                        cola_max = len(pasillo)

            else:  # FIN_ATENCION
                pac.t_alta = t
                anotar(t, TR_ALTA, pac.id, pac.camilla)
                heapq.heappush(camillas_libres, pac.camilla)
                ocupadas -= 1
                if pac.t_llegada >= W:
                    los_lista.append(t - pac.t_llegada)
                    n_altas += 1
                # Fórmula 7: la camilla liberada se asigna al primero del pasillo
                if pasillo:
                    asignar_camilla(t, pasillo.extraer())
            muestrear(t)

        avanzar(H)
        # Las fases de atención se anotan al asignar la cama, con su tiempo real.
        # Orden estable: C precede a M, y el alta queda después de todas las fases.
        if registrar:
            traza.sort(key=lambda e: e[0])
        T = H - W
        n = len(esperas_wq)
        wq = sum(esperas_wq) / n if n else 0.0
        var_wq = (sum((x - wq) ** 2 for x in esperas_wq) / (n - 1)) if n > 1 else 0.0
        lam_eff = n / T if T > 0 else 0.0
        return ResultadoReplica(
            camillas=C,
            horas_medidas=T,
            llegadas=n_llegadas,
            atendidos=n,
            altas=n_altas,
            pendientes_pasillo=len(pasillo),
            psat=st["t_sat"] / T if T > 0 else 0.0,
            wq=wq,
            var_wq=var_wq,
            wq_max=max(esperas_wq) if esperas_wq else 0.0,
            prob_esperar=(sum(1 for x in esperas_wq if x > 1e-9) / n) if n else 0.0,
            lq=st["area_q"] / T if T > 0 else 0.0,
            lq_little=lam_eff * wq,
            los=sum(los_lista) / len(los_lista) if los_lista else 0.0,
            espera_triaje=sum(esperas_tri) / len(esperas_tri) if esperas_tri else 0.0,
            utilizacion=st["area_s"] / (C * T) if T > 0 else 0.0,
            ocupacion_media=st["area_s"] / T if T > 0 else 0.0,
            cola_max=cola_max,
            wq_por_gravedad={g: (wq_g[g] / n_g[g] if n_g[g] else 0.0) for g in niveles},
            n_por_gravedad=dict(n_g),
        )

    # ================================================================= #
    def datos_animacion(self) -> dict:
        """Traza, serie temporal y pacientes para la vista (solo si registrar_traza)."""
        return {
            "traza": self.traza,
            "serie": self.serie,
            "pacientes": [
                {"id": x.id, "llegada": x.t_llegada, "gravedad": x.gravedad,
                 "espera_triaje": x.espera_triaje, "espera_pasillo": x.espera_pasillo,
                 "los": x.los}
                for x in self.pacientes
            ],
            "perfil_lambda": self.demanda.perfil_semanal(),
            "picos": [[h, self.demanda.es_pico_fin_semana(h + 0.5)]
                      for h in range(int(self.horas_traza) + 1)],
        }


def simular(params: ParametrosSimulacion, semilla: int | None = None) -> ResultadoReplica:
    """Atajo: una réplica sin traza (lo usa Monte Carlo)."""
    gen = GeneradorLCG(params.semilla if semilla is None else semilla,
                       params.lcg_a, params.lcg_c, params.lcg_m)
    return SimuladorUrgencias(params, gen).ejecutar()
