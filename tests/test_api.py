import time
from app.controlador.rutas import api

def test_parametros():
    status,d=api('GET','/api/parametros');assert status==200 and len(d['tasas_horarias'])==24
    assert d['triaje_modelo']=='triangular' and d['prioridad_por_gravedad']
    assert d['camillas']==16 and d['dias']==1 and d['calentamiento_h']==4
    assert d['psat_max_pct']==10 and 'costo_camilla_dia' not in d

def test_lcg():
    status,d=api('POST','/api/lcg',{'n_lcg':2000});assert status==200 and d['chi_cuadrado']['n']==2000

def test_distribuciones():
    status,d=api('POST','/api/distribuciones',{'n_lcg':2000});assert status==200
    assert 'Triangular' in d['distribuciones']['triaje']['titulo']
    status,d=api('POST','/api/distribuciones',{'n_lcg':2000,'triaje_modelo':'exponencial'})
    assert 'Exponencial' in d['distribuciones']['triaje']['titulo']

def test_simular():
    status,d=api('POST','/api/simular',{'dias':1,'camillas':12});assert status==200 and d['animacion']['traza']
    assert 0<=d['resultado']['psat']<=1

def test_validacion_400():
    for p in ({'camillas':0},{'dias':99},{'triaje_mu':0},{'erlang_mu':float('nan')}):
        assert api('POST','/api/simular',p)[0]==400

def esperar(id):
    for _ in range(200):
        _,t=api('GET','/api/tareas/'+id)
        if t['estado'] in ('terminada','error'):return t
        time.sleep(.025)
    raise AssertionError('Tarea no terminó')

def test_montecarlo_tarea():
    status,d=api('POST','/api/montecarlo',{'dias':1,'c_min':18,'c_max':19,'replicas':3});assert status==202
    t=esperar(d['id']);assert t['estado']=='terminada' and t['resultado']['optimo'] in (18,19,None)
    assert 'costos' not in t['resultado'] and t['resultado']['metas']['psat_max']==0.10

def test_metas_desde_la_vista():
    status,d=api('POST','/api/montecarlo',{'dias':1,'c_min':20,'c_max':21,'replicas':2,'psat_max_pct':50,'wq_max_min':30,'lq_max':3})
    assert status==202
    t=esperar(d['id']);assert t['resultado']['metas']=={'psat_max':0.5,'wq_max_min':30.0,'lq_max':3.0}
    assert api('POST','/api/montecarlo',{'psat_max_pct':0})[0]==400

def test_escenarios():
    assert [e['clave'] for e in api('GET','/api/escenarios')[1]['escenarios']]==['vacio','medio','lleno']
    status,d=api('POST','/api/escenarios/comparar',{'dias':1,'replicas':2});assert status==202
    assert esperar(d['id'])['estado']=='terminada'
    assert api('POST','/api/escenarios/comparar',{'claves':['nada']})[0]==400

def test_tarea_inexistente():
    assert api('GET','/api/tareas/nada')[0]==404
