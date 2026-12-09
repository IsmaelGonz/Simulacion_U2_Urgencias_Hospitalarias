"""API local HTTP (controlador): valida, llama al modelo y devuelve JSON. INTEGRANTE 4."""
from app.modelo.aleatorios.validacion import validar_lcg, validar_distribuciones
from app.modelo.montecarlo.experimento import barrido_camillas, comparar_escenarios
from app.modelo.simulacion.motor import SimuladorUrgencias
from app.modelo.simulacion.escenarios import listar, obtener
from .parametros import (_num, construir_parametros, construir_barrido,
                         construir_metas, parametros_por_defecto, ErrorValidacion)
from .tareas import gestor
from config import Config


def api(method, path, d=None):
    d = d or {}
    try:
        if method == 'GET' and path == '/api/parametros':
            return 200, parametros_por_defecto()
        if method == 'GET' and path == '/api/escenarios':
            return 200, {'ok': True, 'escenarios': listar()}
        if method == 'GET' and path.startswith('/api/tareas/'):
            t = gestor.obtener(path.rsplit('/', 1)[-1])
            return (200, {'ok': True, **t.to_dict()}) if t else (404, {'ok': False, 'errores': ['Tarea no encontrada']})
        if method != 'POST':
            return 404, {'ok': False, 'errores': ['Ruta no encontrada']}
        if path == '/api/lcg':
            n = _num(d, 'n_lcg', int, 10000, 100, 200000)
            k = _num(d, 'k_chi', int, 10, 2, min(100, n // 5))
            m = _num(d, 'lcg_m', int, 2**32, 2, 2**32)
            return 200, {'ok': True, **validar_lcg(_num(d,'semilla',int,12345,0),
                _num(d,'lcg_a',int,1664525,1,m-1), _num(d,'lcg_c',int,1013904223,0,m-1), m,n,k,0.05)}
        if path == '/api/distribuciones':
            p = construir_parametros(d, 365)
            n = _num(d, 'n_lcg', int, 10000, 100, 200000)
            return 200, {'ok': True, 'distribuciones': validar_distribuciones(p.semilla,n,
                tasa=sum(p.tasas_horarias)/24, tri_a=p.triaje_a, tri_m=p.triaje_m, tri_b=p.triaje_b,
                k=p.erlang_k, mu=p.erlang_mu, prob_gravedad=p.prob_gravedad,
                a=p.lcg_a,c=p.lcg_c,m=p.lcg_m,tri_mu=p.triaje_mu,tri_modelo=p.triaje_modelo)}
        if path == '/api/simular':
            p = construir_parametros(d, Config.MAX_DIAS_ANIMACION)
            s = SimuladorUrgencias(p, registrar_traza=True)
            r = s.ejecutar()
            return 200, {'ok': True,'parametros':p.to_dict(),'resultado':r.to_dict(),'animacion':s.datos_animacion()}
        if path in ('/api/montecarlo','/api/escenarios/comparar'):
            p = construir_parametros(d, Config.MAX_DIAS_MONTECARLO)
            if path.endswith('montecarlo'):
                metas = construir_metas(d)
                b = construir_barrido(d, Config.MAX_REPLICAS, Config.MAX_ESCENARIOS, Config.MAX_TAREAS_MC)
                t = gestor.lanzar(barrido_camillas,p,b['c_min'],b['c_max'],b['replicas'],metas,paso=b['paso'],workers=Config.WORKERS_MC)
            else:
                escenarios = [obtener(x) for x in d.get('claves', ['vacio','medio','lleno'])]
                n = _num(d,'replicas',int,100,2,Config.MAX_REPLICAS)
                t = gestor.lanzar(comparar_escenarios,p,escenarios,n,workers=Config.WORKERS_MC)
            return 202, {'ok':True,'id':t.id}
        return 404, {'ok':False,'errores':['Ruta no encontrada']}
    except (ValueError, TypeError, OverflowError) as e:
        return 400, {'ok':False,'errores':getattr(e,'errores',[str(e)])}
