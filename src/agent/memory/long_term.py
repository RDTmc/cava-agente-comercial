"""
Memoria de largo plazo (semántica + episódica) para CAVA Agente.
Persiste en DuckDB + VSS para recuperación semántica entre sesiones.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import json

from src.rag.database import CAVADatabase
from src.rag.embeddings import EmbeddingsManager


@dataclass
class HechoSemantico:
    """Hecho de conocimiento persistente."""
    entidad_tipo: str      # 'empresa', 'persona', 'producto', 'competidor', 'concepto'
    entidad_nombre: str
    hecho: str             # En lenguaje natural
    confianza: float = 1.0  # 0.0 - 1.0
    fuente: str = "inferido"  # 'investigacion', 'cliente', 'publico', 'inferido'
    embedding: List[float] = None


class LongTermMemory:
    """
    Memoria de largo plazo con dos componentes:
    1. Memoria Semántica: Hechos del dominio (entidades, relaciones) - busca por similitud
    2. Memoria Episódica: Log de ejecuciones pasadas - para aprendizaje y debugging
    """

    def __init__(self, db: CAVADatabase, embeddings: EmbeddingsManager):
        self.db = db
        self.embeddings = embeddings

    def _row_to_dict(self, row) -> Dict:
        """Convertir fila DuckDB a dict."""
        if row is None:
            return None
        cols = [desc[0] for desc in self.db.conn.description]
        return dict(zip(cols, row))

    # ============================================================
    # MEMORIA SEMÁNTICA (Hechos del dominio)
    # ============================================================

    def guardar_hecho(self, hecho: HechoSemantico) -> int:
        """Guardar o actualizar un hecho en memoria semántica."""
        # Verificar si ya existe hecho similar (misma entidad + hecho parecido)
        existentes = self.buscar_hechos_por_entidad(hecho.entidad_tipo, hecho.entidad_nombre)

        for ex in existentes:
            # Si es muy similar, actualizar confianza/fuente
            if self.embeddings.similitud_coseno(ex.get("embedding", []), hecho.embedding or []) > 0.95:
                # Actualizar existente
                self.db.conn.execute("""
                    UPDATE memoria_semantica
                    SET hecho = ?, confianza = ?, fuente = ?, fecha_actualizacion = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, [hecho.hecho, hecho.confianza, hecho.fuente, ex["id"]])
                return ex["id"]

        # Generar embedding si no tiene
        if hecho.embedding is None:
            hecho.embedding = self.embeddings.codificar_uno(hecho.hecho)

        # Insertar nuevo
        return self.db.conn.execute("""
            INSERT INTO memoria_semantica (entidad_tipo, entidad_nombre, hecho, confianza, fuente, embedding)
            VALUES (?, ?, ?, ?, ?, ?) RETURNING id
        """, [hecho.entidad_tipo, hecho.entidad_nombre, hecho.hecho, hecho.confianza, hecho.fuente, hecho.embedding]).fetchone()[0]

    def buscar_hechos_por_entidad(self, entidad_tipo: str, entidad_nombre: str) -> List[Dict]:
        """Buscar hechos exactos por entidad."""
        return [self._row_to_dict(r) for r in self.db.conn.execute("""
            SELECT * FROM memoria_semantica
            WHERE entidad_tipo = ? AND entidad_nombre = ?
            ORDER BY confianza DESC
        """, [entidad_tipo, entidad_nombre]).fetchall()]

    def buscar_hechos_semanticos(
        self,
        consulta: str,
        entidad_tipo: str = None,
        limite: int = 10,
        umbral_similitud: float = 0.7
    ) -> List[Dict]:
        """Buscar hechos por similitud semántica."""
        query_emb = self.embeddings.codificar_uno(consulta)
        return self.db.buscar_hechos_semanticos(
            query_embedding=query_emb,
            entidad_tipo=entidad_tipo,
            limite=limite,
            umbral=1.0 - umbral_similitud  # distancia = 1 - similitud
        )

    def extraer_hechos_de_texto(self, texto: str, entidad_contexto: str = "") -> List[HechoSemantico]:
        """
        Extraer hechos estructurados de texto libre (usando LLM en producción).
        Versión simplificada: heurísticas básicas.
        """
        hechos = []

        # Patrones simples para demo (en producción usar LLM con prompt estructurado)
        import re

        # Empresas mencionadas
        empresas = re.findall(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:SpA|S\.A\.|Ltda\.)', texto)
        for emp in empresas:
            hechos.append(HechoSemantico(
                entidad_tipo="empresa",
                entidad_nombre=emp.strip(),
                hecho=f"Empresa mencionada en contexto: {entidad_contexto}",
                confianza=0.7,
                fuente="extraccion_automatica"
            ))

        # Competidores (palabras clave)
        if any(p in texto.lower() for p in ["competidor", "competencia", "rival"]):
            hechos.append(HechoSemantico(
                entidad_tipo="concepto",
                entidad_nombre="competencia_detectada",
                hecho=f"Contexto menciona competencia: {texto[:200]}",
                confianza=0.6,
                fuente="extraccion_automatica"
            ))

        return hechos

    # ============================================================
    # MEMORIA EPISÓDICA (Log de ejecuciones)
    # ============================================================

    def registrar_ejecucion(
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
        trace_id: str = None
    ) -> int:
        """Registrar ejecución de agente para trazabilidad."""
        return self.db.registrar_memoria_episodica(
            agente=agente,
            tarea=tarea,
            entrada=entrada,
            salida=salida,
            herramientas_usadas=herramientas_usadas,
            tokens_entrada=tokens_entrada,
            tokens_salida=tokens_salida,
            latencia_ms=latencia_ms,
            modelo_usado=modelo_usado,
            exito=exito,
            error_mensaje=error_mensaje,
            origen=origen,
            trace_id=trace_id
        )

    def obtener_historial_agente(
        self,
        agente: str,
        limite: int = 50,
        solo_exitosos: bool = False
    ) -> List[Dict]:
        """Obtener historial de ejecuciones de un agente."""
        sql = """
            SELECT * FROM memoria_episodica
            WHERE agente = ?
        """
        params = [agente]
        if solo_exitosos:
            sql += " AND exito = TRUE"
        sql += " ORDER BY fecha_ejecucion DESC LIMIT ?"
        params.append(limite)

        return [self._row_to_dict(r) for r in self.db.conn.execute(sql, params).fetchall()]

    def analizar_patrones_fallo(self, agente: str, dias: int = 30) -> Dict:
        """Analizar patrones de fallo en ejecuciones recientes."""
        sql = f"""
            SELECT
                error_mensaje,
                COUNT(*) as frecuencia,
                AVG(latencia_ms) as latencia_promedio,
                AVG(tokens_entrada + tokens_salida) as tokens_promedio
            FROM memoria_episodica
            WHERE agente = ?
              AND exito = FALSE
              AND fecha_ejecucion >= CURRENT_TIMESTAMP - INTERVAL '{dias}' DAY
            GROUP BY error_mensaje
            ORDER BY frecuencia DESC
        """
        return [self._row_to_dict(r) for r in self.db.conn.execute(sql, [agente]).fetchall()]

    def obtener_estadisticas_uso(self, agente: str, dias: int = 7) -> Dict:
        """Estadísticas de uso para observabilidad."""
        return self.db.obtener_estadisticas_agente(agente, dias)

    # ============================================================
    # CONSOLIDACIÓN (Episódica → Semántica)
    # ============================================================

    def consolidar_aprendizajes(self, agente: str, dias: int = 7) -> int:
        """
        Convertir patrones exitosos de memoria episódica a hechos semánticos.
        Ej: "El investigador encontró que empresas packaging valoran sostenibilidad" → hecho semántico.
        """
        sql = f"""
            SELECT tarea, salida, herramientas_usadas
            FROM memoria_episodica
            WHERE agente = ?
              AND exito = TRUE
              AND fecha_ejecucion >= CURRENT_TIMESTAMP - INTERVAL '{dias}' DAY
            ORDER BY fecha_ejecucion DESC
            LIMIT 100
        """
        ejecuciones = self.db.conn.execute(sql, [agente]).fetchall()

        hechos_guardados = 0
        for ejec in ejecuciones:
            tarea, salida_json, tools_json = ejec
            try:
                salida = json.loads(salida_json)
                # Extraer insights de la salida (simplificado)
                if isinstance(salida, dict) and "hallazgos" in salida:
                    for hallazgo in salida["hallazgos"]:
                        hecho = HechoSemantico(
                            entidad_tipo="insight",
                            entidad_nombre=f"{agente}_{tarea[:30]}",
                            hecho=hallazgo,
                            confianza=0.8,
                            fuente=f"consolidado_{agente}"
                        )
                        self.guardar_hecho(hecho)
                        hechos_guardados += 1
            except Exception:
                continue

        return hechos_guardados