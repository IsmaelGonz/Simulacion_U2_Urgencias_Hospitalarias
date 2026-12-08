"""Pruebas del motor de eventos discretos (INTEGRANTE 2)."""
import pytest

from app.modelo.simulacion import ParametrosSimulacion, SimuladorUrgencias, simular
from app.modelo.simulacion.colas import ColaPrioridad
from app.modelo.simulacion.demanda import PerfilDemanda
from app.modelo.simulacion.entidades import Paciente


def test_parametros_validos_por_defecto():
    assert ParametrosSimulacion().validar() == []


def test_parametros_invalidos():
    errores = ParametrosSimulacion(camillas=0, triaje_a=0.5, triaje_m=0.1).validar()
    assert len(errores) >= 2


def test_reproducible_con_misma_semilla():
    p = ParametrosSimulacion(dias=3)
    assert simular(p, 99).to_dict() == simular(p, 99).to_dict()


def test_metricas_coherentes():
    r = simular(ParametrosSimulacion(dias=10, camillas=16), 7)
    assert 0 <= r.psat <= 1
    assert 0 <= r.utilizacion <= 1
    assert r.wq >= 0 and r.lq >= 0
    assert r.los >= r.wq
    assert r.ocupacion_media <= 16


def test_mas_camillas_menos_espera():
    p = ParametrosSimulacion(dias=15)
    pocas = simular(p.copia(camillas=14), 5)
    muchas = simular(p.copia(camillas=22), 5)
    assert muchas.wq < pocas.wq
    assert muchas.psat < pocas.psat


def test_cola_prioridad_ordena_por_gravedad():
    c = ColaPrioridad()
    for i, g in enumerate([4, 1, 3, 1]):
        pac = Paciente(i, 0.0, gravedad=g, t_fin_triaje=float(i))
        c.agregar(pac)
    assert [c.extraer().id for _ in range(4)] == [1, 3, 2, 0]


def test_pico_fin_de_semana():
    perfil = PerfilDemanda(ParametrosSimulacion(dia_inicio=0))
    viernes_22h = 4 * 24 + 22
    martes_22h = 1 * 24 + 22
    sabado_03h = 5 * 24 + 3
    assert perfil.es_pico_fin_semana(viernes_22h)
    assert perfil.es_pico_fin_semana(sabado_03h)
    assert not perfil.es_pico_fin_semana(martes_22h)


def test_traza_consistente():
    sim = SimuladorUrgencias(ParametrosSimulacion(dias=2, camillas=12),
                             registrar_traza=True, horas_traza=24)
    sim.ejecutar()
    datos = sim.datos_animacion()
    camas_ocupadas = set()
    for t, cod, pid, extra in datos["traza"]:
        if cod == "C":
            assert extra not in camas_ocupadas
            camas_ocupadas.add(extra)
        elif cod == "A":
            camas_ocupadas.discard(extra)
        assert len(camas_ocupadas) <= 12
    # la cola nunca es negativa
    assert all(s[2] >= 0 for s in datos["serie"])


def test_little_aproximado_en_sistema_estable():
    r = simular(ParametrosSimulacion(dias=60, camillas=20), 3)
    assert r.lq == pytest.approx(r.lq_little, rel=0.15, abs=0.05)


def test_escenarios_ordenados_por_carga():
    from app.modelo.simulacion.escenarios import ESCENARIOS
    base = ParametrosSimulacion(dias=10, camillas=16)
    util = [simular(ESCENARIOS[c].aplicar(base), 4).utilizacion for c in ("vacio", "medio", "lleno")]
    assert util[0] < util[1] < util[2]


def test_escenario_no_cambia_capacidad():
    from app.modelo.simulacion.escenarios import obtener
    p = obtener("lleno").aplicar(ParametrosSimulacion(camillas=20))
    assert p.camillas == 20 and p.factor_fin_semana == 1.8


def test_flujo_3d_y_fifo():
    p=ParametrosSimulacion(dias=1,camillas=2,calentamiento_h=0,prioridad_por_gravedad=False)
    sim=SimuladorUrgencias(p,registrar_traza=True);r=sim.ejecutar()
    estados={};camillas={};cola=[];fases={};tri={};altas=0;ultimo=0
    for t,c,pid,x in sim.traza:
        assert t>=ultimo;ultimo=t
        if c=='L':assert pid not in estados;estados[pid]='L'
        elif c=='R':assert estados[pid]=='L';estados[pid]='R'
        elif c=='Q':assert estados[pid]=='R';estados[pid]='Q'
        elif c=='T':assert estados[pid]=='Q' and x not in tri;tri[x]=pid;estados[pid]='T'
        elif c=='F':assert estados[pid]=='T';tri={a:b for a,b in tri.items() if b!=pid};estados[pid]='F'
        elif c=='P':assert estados[pid]=='F' and len(camillas)==p.camillas;cola.append(pid);estados[pid]='P'
        elif c=='C':
            assert estados[pid] in ('F','P') and x not in camillas
            if cola:assert cola.pop(0)==pid
            camillas[x]=pid;estados[pid]='C';fases[pid]=0
        elif c=='M':assert estados[pid]=='C' and x==fases[pid]+1;fases[pid]=x
        elif c=='A':assert camillas.pop(x)==pid and fases[pid]==p.erlang_k;estados[pid]='A';altas+=1
        assert len(camillas)<=p.camillas and len(tri)<=p.enfermeras_triaje
    assert altas==r.altas and len(cola)==r.pendientes_pasillo
    assert len(estados)==r.llegadas and len(camillas)+altas+len(cola)+sum(v in ('Q','T') for v in estados.values())==r.llegadas
    assert r.to_dict()==SimuladorUrgencias(p).ejecutar().to_dict()


def test_pasillo_respeta_prioridad_por_gravedad():
    """Cada vez que se libera una camilla entra el paciente más grave del pasillo
    (ESI 1 antes que 5) y, a igual gravedad, el que terminó triaje primero."""
    p = ParametrosSimulacion(dias=2, camillas=6, calentamiento_h=0)
    assert p.prioridad_por_gravedad
    sim = SimuladorUrgencias(p, registrar_traza=True)
    sim.ejecutar()
    gravedad, fin_triaje, pasillo = {}, {}, set()
    comprobados = 0
    for t, c, pid, x in sim.traza:
        if c == "F":
            gravedad[pid], fin_triaje[pid] = x, t
        elif c == "P":
            pasillo.add(pid)
        elif c == "C" and pid in pasillo:
            esperado = min(pasillo, key=lambda q: (gravedad[q], fin_triaje[q], q))
            assert (gravedad[pid], fin_triaje[pid]) == (gravedad[esperado], fin_triaje[esperado])
            pasillo.discard(pid)
            comprobados += 1
    assert comprobados > 20


def test_prioridad_reduce_espera_de_los_graves():
    base = ParametrosSimulacion(dias=10, camillas=15)
    con = simular(base, 8)
    sin = simular(base.copia(prioridad_por_gravedad=False), 8)
    assert con.wq_por_gravedad[1] < sin.wq_por_gravedad[1]
    assert con.wq_por_gravedad[5] > sin.wq_por_gravedad[5]
