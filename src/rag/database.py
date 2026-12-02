"""
Módulo de base de datos DuckDB + VSS para CAVA Agente Comercial.
Proporciona conexión, inicialización y helpers para CRM y RAG.
"""

import duckdb
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
import json
from datetime import datetime


class CAVADatabase:
    """Wrapper para DuckDB con VSS, compatible con migración a pgvector."""

    def __init__(self, db_path: str = "data/cava.duckdb"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[duckdb.DuckDBPyConnection] = None

    @property
    def conn(self) -> duckdb.DuckDBPyConnection:
        """Conexión perezosa con VSS cargado y HNSW persistence habilitado."""
        if self._conn is None:
            self._conn = duckdb.connect(str(self.db_path))
            self._conn.execute("INSTALL vss; LOAD vss;")
            # Habilitar persistencia experimental de índices HNSW
            self._conn.execute("SET hnsw_enable_experimental_persistence = true;")
        return self._conn

    def close(self):
        """Cerrar conexión."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    # ============================================================
    # INICIALIZACIÓN
    # ============================================================

    def inicializar_esquema(self, schema_path: str = "data/schema.sql"):
        """Ejecutar script SQL de esquema."""
        with open(schema_path, 'r', encoding='utf-8') as f:
            sql = f.read()
        # DuckDB no soporta múltiples statements en un execute,
        # dividimos por ';' (simple, asume SQL bien formado)
        statements = [s.strip() for s in sql.split(';') if s.strip()]
        for stmt in statements:
            try:
                self.conn.execute(stmt)
            except Exception as e:
                err = str(e).lower()
                # Ignorar errores de "ya existe" para índices/tablas/constraints
                if any(x in err for x in ["already exists", "duplicate key", "constraint error"]):
                    continue
                raise
        print(f"[OK] Esquema inicializado en {self.db_path}")

    def verificar_conexion(self) -> bool:
        """Verificar que la BD responde y VSS está cargado."""
        try:
            result = self.conn.execute("SELECT 1 as test").fetchone()
            vss_check = self.conn.execute(
                "SELECT * FROM pragma_extensions WHERE extension_name = 'vss'"
            ).fetchone()
            return result is not None and vss_check is not None
        except Exception:
            return False

    # ============================================================
    # HELPERS CRM
    # ============================================================

    def insertar_empresa(self, empresa: Dict[str, Any]) -> int:
        """Insertar empresa, retorna ID. Omite 'id' para usar sequence por defecto."""
        # No incluir 'id' para que use DEFAULT nextval('seq_empresas')
        datos = {k: v for k, v in empresa.items() if k != "id"}
        cols = ', '.join(datos.keys())
        placeholders = ', '.join(['?'] * len(datos))
        sql = f"INSERT INTO empresas ({cols}) VALUES ({placeholders}) RETURNING id"
        return self.conn.execute(sql, list(datos.values())).fetchone()[0]

    def obtener_empresa(self, empresa_id: int) -> Optional[Dict]:
        row = self.conn.execute(
            "SELECT * FROM empresas WHERE id = ?", [empresa_id]
        ).fetchone()
        if row:
            cols = [desc[0] for desc in self.conn.description]
            return dict(zip(cols, row))
        return None

    def _row_to_dict(self, row) -> Dict:
        """Convertir fila DuckDB a dict usando nombres de columna."""
        if row is None:
            return None
        cols = [desc[0] for desc in self.conn.description]
        return dict(zip(cols, row))

    def buscar_empresas(self, filtros: Dict = None, limite: int = 50,
                        excluir_test: bool = True) -> List[Dict]:
        """Buscar empresas con filtros opcionales (búsqueda parcial e insensible a mayúsculas)."""
        sql = "SELECT * FROM empresas"
        params = []
        where_clauses = []
        if filtros:
            for k, v in filtros.items():
                where_clauses.append(f"lower({k}) LIKE lower(?)")
                params.append(f"%{v}%")
        if excluir_test:
            where_clauses.append(
                "(lower(nombre) NOT LIKE '%test%' "
                "AND lower(nombre) NOT LIKE '%prueba%' "
                "AND lower(nombre) NOT LIKE '%demo%' "
                "AND lower(coalesce(industria,'')) <> 'test' "
                "AND lower(coalesce(fuente_origen,'')) <> 'test')"
            )
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        sql += " ORDER BY fecha_creacion DESC LIMIT ?"
        params.append(limite)
        return [self._row_to_dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def insertar_oportunidad(self, oportunidad: Dict[str, Any]) -> int:
        cols = ', '.join(oportunidad.keys())
        placeholders = ', '.join(['?'] * len(oportunidad))
        sql = f"INSERT INTO oportunidades ({cols}) VALUES ({placeholders}) RETURNING id"
        return self.conn.execute(sql, list(oportunidad.values())).fetchone()[0]

    def actualizar_etapa_oportunidad(self, oportunidad_id: int, etapa: str, **kwargs):
        """Actualizar etapa y campos extra de una oportunidad."""
        campos = ["etapa = ?", "fecha_actualizacion = CURRENT_TIMESTAMP"]
        params = [etapa]
        for k, v in kwargs.items():
            campos.append(f"{k} = ?")
            params.append(v)
        params.append(oportunidad_id)
        sql = f"UPDATE oportunidades SET {', '.join(campos)} WHERE id = ?"
        self.conn.execute(sql, params)

    def obtener_pipeline(self, etapa: str = None) -> List[Dict]:
        """Obtener vista completa del pipeline."""
        sql = "SELECT * FROM v_pipeline_completo"
        params = []
        if etapa:
            sql += " WHERE etapa = ?"
            params.append(etapa)
        return [self._row_to_dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def registrar_actividad(self, actividad: Dict[str, Any]) -> int:
        cols = ', '.join(actividad.keys())
        placeholders = ', '.join(['?'] * len(actividad))
        sql = f"INSERT INTO actividades ({cols}) VALUES ({placeholders}) RETURNING id"
        return self.conn.execute(sql, list(actividad.values())).fetchone()[0]

    def obtener_actividades_oportunidad(self, oportunidad_id: int) -> List[Dict]:
        return [self._row_to_dict(r) for r in self.conn.execute(
            "SELECT * FROM actividades WHERE oportunidad_id = ? ORDER BY fecha_actividad DESC",
            [oportunidad_id]
        ).fetchall()]

    # ============================================================
    # HELPERS RAG / MEMORIA VECTORIAL
    # ============================================================

    def insertar_documento_conocimiento(
        self,
        titulo: str,
        categoria: str,
        contenido: str,
        metadata: Dict = None,
        embedding: List[float] = None
    ) -> int:
        """Insertar documento en base de conocimiento."""
        sql = """
        INSERT INTO documentos_conocimiento (titulo, categoria, contenido, metadata, embedding)
        VALUES (?, ?, ?, ?, ?) RETURNING id
        """
        meta_json = json.dumps(metadata, ensure_ascii=False) if metadata else '{}'
        emb = embedding if embedding else [0.0] * 1536  # placeholder
        return self.conn.execute(sql, [titulo, categoria, contenido, meta_json, emb]).fetchone()[0]

    def buscar_documentos_similares(
        self,
        query_embedding: List[float],
        limite: int = 5,
        umbral_distancia: float = 0.5,
        categoria: str = None
    ) -> List[Dict]:
        """
        Búsqueda vectorial por similitud coseno (operador <=>).
        Retorna documentos ordenados por distancia (menor = más similar).
        """
        sql = """
        SELECT
            id, titulo, categoria, contenido, metadata,
            embedding <=> ? AS distancia
        FROM documentos_conocimiento
        WHERE embedding <=> ? < ?
        """
        params = [query_embedding, query_embedding, umbral_distancia]
        if categoria:
            sql += " AND categoria = ?"
            params.append(categoria)
        sql += " ORDER BY distancia LIMIT ?"
        params.append(limite)

        rows = self.conn.execute(sql, params).fetchall()
        return [
            {
                "id": r[0], "titulo": r[1], "categoria": r[2],
                "contenido": r[3], "metadata": json.loads(r[4]),
                "distancia": r[5]
            }
            for r in rows
        ]

    def buscar_hechos_semanticos(
        self,
        query_embedding: List[float],
        entidad_tipo: str = None,
        limite: int = 10,
        umbral: float = 0.4
    ) -> List[Dict]:
        """Buscar en memoria semántica de hechos."""
        sql = """
        SELECT id, entidad_tipo, entidad_nombre, hecho, confianza, fuente,
               embedding <=> ? AS distancia
        FROM memoria_semantica
        WHERE embedding <=> ? < ?
        """
        params = [query_embedding, query_embedding, umbral]
        if entidad_tipo:
            sql += " AND entidad_tipo = ?"
            params.append(entidad_tipo)
        sql += " ORDER BY distancia LIMIT ?"
        params.append(limite)

        rows = self.conn.execute(sql, params).fetchall()
        return [
            {
                "id": r[0], "entidad_tipo": r[1], "entidad_nombre": r[2],
                "hecho": r[3], "confianza": r[4], "fuente": r[5],
                "distancia": r[6]
            }
            for r in rows
        ]

    def registrar_memoria_episodica(
        self,
        agente: str,
        tarea: str,
        entrada: Dict,
        salida: Dict,
        herramientas_usadas: List[str],
        tokens_entrada: int,
        tokens_salida: int,
        latencia_ms: int,
        modelo_usado: str,
        exito: bool = True,
        error_mensaje: str = None
    ) -> int:
        """Registrar ejecución de agente para trazabilidad."""
        sql = """
        INSERT INTO memoria_episodica
        (agente, tarea, entrada, salida, herramientas_usadas,
         tokens_entrada, tokens_salida, latencia_ms, modelo_usado, exito, error_mensaje)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
        """
        return self.conn.execute(sql, [
            agente, tarea,
            json.dumps(entrada, ensure_ascii=False),
            json.dumps(salida, ensure_ascii=False),
            json.dumps(herramientas_usadas, ensure_ascii=False),
            tokens_entrada, tokens_salida, latencia_ms, modelo_usado,
            exito, error_mensaje
        ]).fetchone()[0]

    def obtener_estadisticas_agente(self, agente: str, dias: int = 7) -> Dict:
        """Estadísticas de uso de un agente (para observabilidad)."""
        # DuckDB no soporta INTERVAL parameterizado, usar f-string para días
        sql = f"""
        SELECT
            COUNT(*) as total_ejecuciones,
            AVG(latencia_ms) as latencia_promedio_ms,
            SUM(tokens_entrada) as total_tokens_entrada,
            SUM(tokens_salida) as total_tokens_salida,
            SUM(CASE WHEN exito THEN 1 ELSE 0 END) * 1.0 / COUNT(*) as tasa_exito,
            AVG(tokens_entrada + tokens_salida) as tokens_promedio_por_ejecucion
        FROM memoria_episodica
        WHERE agente = ?
          AND fecha_ejecucion >= CURRENT_TIMESTAMP - INTERVAL '{dias}' DAY
        """
        row = self.conn.execute(sql, [agente]).fetchone()
        if row and row[0]:
            return {
                "total_ejecuciones": row[0],
                "latencia_promedio_ms": round(row[1] or 0, 2),
                "total_tokens_entrada": row[2] or 0,
                "total_tokens_salida": row[3] or 0,
                "tasa_exito": round(row[4] or 0, 4),
                "tokens_promedio_por_ejecucion": round(row[5] or 0, 2)
            }
        return {
            "total_ejecuciones": 0, "latencia_promedio_ms": 0,
            "total_tokens_entrada": 0, "total_tokens_salida": 0,
            "tasa_exito": 0, "tokens_promedio_por_ejecucion": 0
        }


# Instancia global singleton (patrón simple para la app)
_db_instance: Optional[CAVADatabase] = None


def get_db(db_path: str = "data/cava.duckdb") -> CAVADatabase:
    """Obtener instancia singleton de la BD."""
    global _db_instance
    if _db_instance is None:
        _db_instance = CAVADatabase(db_path)
    return _db_instance


def init_db(db_path: str = "data/cava.duckdb") -> CAVADatabase:
    """Inicializar BD y esquemas (llamar al arranque)."""
    global _db_instance
    _db_instance = CAVADatabase(db_path)
    _db_instance.inicializar_esquema()
    return _db_instance