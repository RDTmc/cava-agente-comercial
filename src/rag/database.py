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
        # Migración: distinguir origen de la ejecución (chat/api/test/legado).
        # Las filas previas quedan como 'legado' porque no hay forma fiable de
        # clasificarlas retroactivamente.
        try:
            self.conn.execute(
                "ALTER TABLE memoria_episodica ADD COLUMN IF NOT EXISTS origen VARCHAR DEFAULT 'legado'"
            )
            self.conn.execute(
                "ALTER TABLE memoria_episodica ADD COLUMN IF NOT EXISTS trace_id VARCHAR"
            )
            # Observabilidad fina (EP3): TTFT y costo por turno.
            self.conn.execute(
                "ALTER TABLE memoria_episodica ADD COLUMN IF NOT EXISTS ttft_ms INTEGER"
            )
            self.conn.execute(
                "ALTER TABLE memoria_episodica ADD COLUMN IF NOT EXISTS costo_usd DOUBLE"
            )
            # Las filas legadas guardaban solo la latencia de la última llamada LLM
            # (0 si el turno fue solo de herramientas). Un 0 no significa "0 ms":
            # se deja NULL para que no arrastre promedios/percentiles.
            self.conn.execute(
                "UPDATE memoria_episodica SET latencia_ms = NULL "
                "WHERE latencia_ms = 0 AND origen = 'legado'"
            )
        except Exception:
            pass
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
        if embedding:
            emb = embedding
        else:
            # Sin embedding explícito, calcularlo: un vector de relleno de
            # dimensión incorrecta rompía la inserción y no sería recuperable.
            from src.rag.embeddings import get_embeddings
            emb = get_embeddings().codificar_uno(contenido)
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
                "contenido": r[3],
                "metadata": json.loads(r[4]) if r[4] else {},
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
        error_mensaje: str = None,
        origen: str = "api",
        trace_id: str = None,
        ttft_ms: int = None,
        costo_usd: float = None
    ) -> int:
        """Registrar ejecución de agente para trazabilidad.

        `origen` identifica de dónde vino la ejecución: 'chat' (usuario real),
        'test' (suites automatizadas), 'api' (programático) o 'legado'.
        `ttft_ms` y `costo_usd` son métricas finas del turno (None si no aplican).
        """
        sql = """
        INSERT INTO memoria_episodica
        (agente, tarea, entrada, salida, herramientas_usadas,
         tokens_entrada, tokens_salida, latencia_ms, ttft_ms, costo_usd,
         modelo_usado, exito, error_mensaje, origen, trace_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
        """
        return self.conn.execute(sql, [
            agente, tarea,
            json.dumps(entrada, ensure_ascii=False),
            json.dumps(salida, ensure_ascii=False),
            json.dumps(herramientas_usadas, ensure_ascii=False),
            tokens_entrada, tokens_salida, latencia_ms, ttft_ms, costo_usd,
            modelo_usado,
            exito, error_mensaje, origen, trace_id
        ]).fetchone()[0]

    def _filtro_metricas(self, dias: int = 7, incluir_test: bool = False,
                         incluir_legado: bool = True) -> tuple:
        """Construir cláusula WHERE común para métricas históricas."""
        condiciones = []
        if dias and dias > 0:
            condiciones.append(
                f"fecha_ejecucion >= CURRENT_TIMESTAMP - INTERVAL '{int(dias)}' DAY"
            )
        if not incluir_test:
            condiciones.append("(origen IS NULL OR origen <> 'test')")
        if not incluir_legado:
            condiciones.append("(origen IS NOT NULL AND origen <> 'legado')")
        where = (" WHERE " + " AND ".join(condiciones)) if condiciones else ""
        return where, []

    def obtener_estadisticas_agente(self, agente: str, dias: int = 7,
                                    incluir_test: bool = False,
                                    incluir_legado: bool = True) -> Dict:
        """Estadísticas históricas de un agente (persistidas en DuckDB)."""
        where, params = self._filtro_metricas(dias, incluir_test, incluir_legado)
        sql = f"""
        SELECT
            COUNT(*) as total_ejecuciones,
            COALESCE(AVG(latencia_ms), 0) as latencia_promedio_ms,
            COALESCE(MEDIAN(latencia_ms), 0) as latencia_mediana_ms,
            COALESCE(QUANTILE_CONT(latencia_ms, 0.95), 0) as latencia_p95_ms,
            COALESCE(SUM(tokens_entrada), 0) as total_tokens_entrada,
            COALESCE(SUM(tokens_salida), 0) as total_tokens_salida,
            COALESCE(AVG(tokens_entrada + tokens_salida), 0) as tokens_promedio_por_ejecucion,
            COALESCE(AVG(CASE WHEN exito THEN 1 ELSE 0 END), 0) as tasa_exito,
            COALESCE(SUM(CASE WHEN exito THEN 0 ELSE 1 END), 0) as total_errores
        FROM memoria_episodica
        {where}{' AND ' if where else ' WHERE '}agente = ?
        """
        row = self.conn.execute(sql, params + [agente]).fetchone()
        if row and row[0]:
            return {
                "total_ejecuciones": int(row[0]),
                "latencia_promedio_ms": round(float(row[1] or 0), 1),
                "latencia_mediana_ms": round(float(row[2] or 0), 1),
                "latencia_p95_ms": round(float(row[3] or 0), 1),
                "total_tokens_entrada": int(row[4] or 0),
                "total_tokens_salida": int(row[5] or 0),
                "tokens_promedio_por_ejecucion": round(float(row[6] or 0), 1),
                "tasa_exito": round(float(row[7] or 0), 4),
                "total_errores": int(row[8] or 0),
            }
        return {
            "total_ejecuciones": 0, "latencia_promedio_ms": 0,
            "latencia_mediana_ms": 0, "latencia_p95_ms": 0,
            "total_tokens_entrada": 0, "total_tokens_salida": 0,
            "tokens_promedio_por_ejecucion": 0, "tasa_exito": 0,
            "total_errores": 0,
        }

    def obtener_metricas_por_agente(self, dias: int = 7, incluir_test: bool = False,
                                    incluir_legado: bool = True) -> List[Dict]:
        """Métricas históricas agregadas de todos los agentes."""
        where, params = self._filtro_metricas(dias, incluir_test, incluir_legado)
        sql = f"""
        SELECT
            agente,
            COUNT(*) as total_ejecuciones,
            COALESCE(AVG(latencia_ms), 0) as latencia_promedio_ms,
            COALESCE(MEDIAN(latencia_ms), 0) as latencia_mediana_ms,
            COALESCE(QUANTILE_CONT(latencia_ms, 0.95), 0) as latencia_p95_ms,
            COALESCE(SUM(tokens_entrada), 0) as total_tokens_entrada,
            COALESCE(SUM(tokens_salida), 0) as total_tokens_salida,
            COALESCE(AVG(CASE WHEN exito THEN 1 ELSE 0 END), 0) as tasa_exito,
            COALESCE(SUM(CASE WHEN exito THEN 0 ELSE 1 END), 0) as total_errores
        FROM memoria_episodica
        {where}
        GROUP BY agente
        ORDER BY total_ejecuciones DESC
        """
        filas = self.conn.execute(sql, params).fetchall()
        return [{
            "agente": r[0],
            "total_ejecuciones": int(r[1] or 0),
            "latencia_promedio_ms": round(float(r[2] or 0), 1),
            "latencia_mediana_ms": round(float(r[3] or 0), 1),
            "latencia_p95_ms": round(float(r[4] or 0), 1),
            "total_tokens_entrada": int(r[5] or 0),
            "total_tokens_salida": int(r[6] or 0),
            "tasa_exito": round(float(r[7] or 0), 4),
            "total_errores": int(r[8] or 0),
        } for r in filas]

    def obtener_resumen_metricas(self, dias: int = 7, incluir_test: bool = False,
                                 incluir_legado: bool = True) -> Dict:
        """Totales globales para el encabezado de Métricas."""
        where, params = self._filtro_metricas(dias, incluir_test, incluir_legado)
        sql = f"""
        SELECT COUNT(*), COALESCE(AVG(latencia_ms), 0),
               COALESCE(QUANTILE_CONT(latencia_ms, 0.95), 0),
               COALESCE(SUM(tokens_entrada + tokens_salida), 0),
               COALESCE(AVG(CASE WHEN exito THEN 1 ELSE 0 END), 0),
               COUNT(DISTINCT agente)
        FROM memoria_episodica {where}
        """
        r = self.conn.execute(sql, params).fetchone()
        return {
            "total_ejecuciones": int(r[0] or 0),
            "latencia_promedio_ms": round(float(r[1] or 0), 1),
            "latencia_p95_ms": round(float(r[2] or 0), 1),
            "total_tokens": int(r[3] or 0),
            "tasa_exito": round(float(r[4] or 0), 4),
            "agentes_activos": int(r[5] or 0),
        }

    def obtener_serie_temporal_agentes(self, dias: int = 7, incluir_test: bool = False,
                                       incluir_legado: bool = True) -> List[Dict]:
        """Ejecuciones y latencia por día y agente (para gráfico histórico)."""
        where, params = self._filtro_metricas(dias, incluir_test, incluir_legado)
        sql = f"""
        SELECT CAST(fecha_ejecucion AS DATE) AS dia,
               agente,
               COUNT(*) AS ejecuciones,
               COALESCE(AVG(latencia_ms), 0) AS latencia_promedio_ms,
               COALESCE(AVG(CASE WHEN exito THEN 1 ELSE 0 END), 0) AS tasa_exito
        FROM memoria_episodica {where}
        GROUP BY 1, 2
        ORDER BY 1, 2
        """
        return [{
            "dia": r[0],
            "agente": r[1],
            "ejecuciones": int(r[2] or 0),
            "latencia_promedio_ms": round(float(r[3] or 0), 1),
            "tasa_exito": round(float(r[4] or 0), 4),
        } for r in self.conn.execute(sql, params).fetchall()]

    def contar_origenes_metricas(self) -> Dict[str, int]:
        """Conteo de ejecuciones por origen (para avisar de datos legados)."""
        filas = self.conn.execute(
            "SELECT COALESCE(origen, 'legado') AS origen, COUNT(*) "
            "FROM memoria_episodica GROUP BY 1"
        ).fetchall()
        return {r[0]: int(r[1]) for r in filas}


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