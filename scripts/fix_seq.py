import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.rag.database import init_db
db = init_db('data/cava.duckdb')

# Fix sequences to match max IDs
tables = [
    ('empresas', 'seq_empresas'),
    ('contactos', 'seq_contactos'),
    ('oportunidades', 'seq_oportunidades'),
    ('actividades', 'seq_actividades'),
    ('propuestas', 'seq_propuestas'),
    ('plantillas', 'seq_plantillas'),
    ('documentos_conocimiento', 'seq_documentos_conocimiento'),
    ('memoria_episodica', 'seq_memoria_episodica'),
    ('memoria_semantica', 'seq_memoria_semantica'),
]

for table, seq in tables:
    max_id = db.conn.execute(f"SELECT COALESCE(MAX(id), 0) FROM {table}").fetchone()[0]
    next_val = max_id + 1
    # Advance sequence by calling nextval enough times
    current = db.conn.execute(f"SELECT nextval('{seq}')").fetchone()[0]
    while current < next_val:
        current = db.conn.execute(f"SELECT nextval('{seq}')").fetchone()[0]
    print(f"Fixed {table}: max_id={max_id}, seq now at {current}")

# Verify
for table, seq in tables:
    seq_val = db.conn.execute(f"SELECT nextval('{seq}')").fetchone()[0]
    max_id = db.conn.execute(f"SELECT MAX(id) FROM {table}").fetchone()[0]
    print(f"{table}: nextval={seq_val}, max_id={max_id}")