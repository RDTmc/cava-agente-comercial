import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.rag.database import init_db
from src.agent import CAVAAgent

db = init_db('data/cava.duckdb')
agent = CAVAAgent(db, test_mode=True)

test_cases = [
    ('Investiga empresa TechFood Chile', {'lead_id': 1}),
    ('Como va el pipeline?', {}),
    ('Genera propuesta para opp 1', {'oportunidad_id': 1}),
    ('Reactiva leads frios', {}),
    ('Dame info del lead', {'lead_id': 2}),
]

for msg, kwargs in test_cases:
    print('=== ' + msg + ' ===')
    result = agent.procesar_mensaje(msg, **kwargs)
    print('Agente: ' + result['agente_activo'])
    print('Tools: ' + str(result['tools_usadas']))
    print('Respuesta: ' + result['respuesta'][:100] + '...')
    print()

stats = agent.obtener_estadisticas()
print('=== ESTADISTICAS FINALES ===')
for k, v in stats.items():
    print(k + ': ' + str(v['total_ejecuciones']) + ' ejec, ' + str(round(v['tasa_exito']*100,1)) + '% exito')

db.close()