import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.rag.database import init_db
db = init_db('data/cava.duckdb')
seq = db.conn.execute("SELECT nextval('seq_empresas')").fetchone()
print("Next seq_empresas:", seq)
max_id = db.conn.execute("SELECT MAX(id) FROM empresas").fetchone()
print("Max id empresas:", max_id)