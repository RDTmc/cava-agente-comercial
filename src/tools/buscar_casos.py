"""
Tool: Buscar Casos de Estudio.
Busca casos relevantes en la base de conocimiento por similitud semántica.
"""

from typing import Dict, Any, List, Optional
from functools import lru_cache
from langchain_core.tools import tool
from src.rag.database import CAVADatabase
from src.rag.embeddings import get_embeddings


@lru_cache(maxsize=1)
def _get_embeddings():
    """Cache de embeddings para no recargar el modelo en cada búsqueda."""
    return get_embeddings()


@tool
def buscar_casos(
    db: CAVADatabase,
    query: str = None,
    oportunidad_id: int = None,
    lead_id: int = None,
    empresa_id: int = None,
    categoria: str = "caso_estudio",
    limite: int = 5,
    umbral_similitud: float = 0.7
) -> List[Dict[str, Any]]:
    """
    Buscar casos de estudio relevantes.

    ENTRADA:
        - query: Texto de búsqueda libre
        - oportunidad_id: Buscar casos relevantes para esta oportunidad
        - lead_id: Buscar casos para este lead (alias empresa_id)
        - empresa_id: Buscar casos para esta empresa
        - categoria: Categoría de documentos a buscar
        - limite: Máximo resultados
        - umbral_similitud: Umbral mínimo de similitud coseno (0-1)

    SALIDA:
        Lista de casos con metadata y similitud.

    REGLA QUE ACTIVA: Cuando se necesita contexto semántico de casos similares.
    """
    # Validación de entrada
    if not any([query, oportunidad_id, lead_id, empresa_id]):
        return []

    embeddings = _get_embeddings()

    # Determinar query de búsqueda
    if not query:
        query = _construir_query_contexto(db, oportunidad_id, lead_id, empresa_id)

    if not query:
        return []

    # Generar embedding de la query
    query_emb = embeddings.codificar_uno(query)

    # Buscar en base de conocimiento
    resultados = db.buscar_documentos_similares(
        query_embedding=query_emb,
        limite=limite,
        umbral_distancia=1.0 - umbral_similitud,  # distancia = 1 - similitud
        categoria=categoria
    )

    # Enriquecer resultados
    for r in resultados:
        r["similitud"] = round(1.0 - r["distancia"], 3)
        r["relevancia"] = _clasificar_relevancia(r["similitud"])

    return resultados


def _construir_query_contexto(
    db: CAVADatabase,
    oportunidad_id: int = None,
    lead_id: int = None,
    empresa_id: int = None
) -> str:
    """Construir query de búsqueda basada en contexto de oportunidad/empresa."""
    partes = []

    # Por oportunidad
    if oportunidad_id:
        row = db.conn.execute("""
            SELECT o.nombre, o.descripcion, e.industria, e.tamaño, e.nombre as empresa_nombre
            FROM oportunidades o
            JOIN empresas e ON o.empresa_id = e.id
            WHERE o.id = ?
        """, [oportunidad_id]).fetchone()
        if row:
            cols = [desc[0] for desc in db.conn.description]
            opp = dict(zip(cols, row))
            partes.append(f"Proyecto: {opp['nombre']}")
            partes.append(f"Empresa: {opp['empresa_nombre']} ({opp['industria']}, {opp['tamaño']})")
            if opp.get('descripcion'):
                partes.append(opp['descripcion'])

    # Por empresa
    elif lead_id or empresa_id:
        eid = empresa_id or lead_id
        row = db.conn.execute("""
            SELECT nombre, industria, tamaño, descripcion FROM empresas WHERE id = ?
        """, [eid]).fetchone()
        if row:
            cols = [desc[0] for desc in db.conn.description]
            emp = dict(zip(cols, row))
            partes.append(f"Empresa: {emp['nombre']} ({emp['industria']}, {emp['tamaño']})")
            if emp.get('descripcion'):
                partes.append(emp['descripcion'])

    return " | ".join(partes)


def _clasificar_relevancia(similitud: float) -> str:
    """Clasificar relevancia por score de similitud."""
    if similitud >= 0.85:
        return "MUY_ALTA"
    elif similitud >= 0.75:
        return "ALTA"
    elif similitud >= 0.65:
        return "MEDIA"
    elif similitud >= 0.55:
        return "BAJA"
    return "MUY_BAJA"


def buscar_casos_por_filtros(
    db: CAVADatabase,
    industria: str = None,
    tamaño: str = None,
    servicios: List[str] = None,
    año: int = None,
    limite: int = 10
) -> List[Dict[str, Any]]:
    """
    Buscar casos por filtros estructurados (metadata).
    Útil cuando se conocen criterios exactos.
    """
    sql = "SELECT * FROM documentos_conocimiento WHERE categoria = 'caso_estudio'"
    params = []

    if industria:
        sql += " AND metadata->>'$.industria' = ?"
        params.append(industria)
    if tamaño:
        sql += " AND metadata->>'$.tamaño' = ?"
        params.append(tamaño)
    if año:
        sql += " AND CAST(metadata->>'$.año' AS INTEGER) = ?"
        params.append(año)

    sql += " ORDER BY fecha_creacion DESC LIMIT ?"
    params.append(limite)

    rows = db.conn.execute(sql, params).fetchall()
    resultados = []
    for row in rows:
        cols = [desc[0] for desc in db.conn.description]
        doc = dict(zip(cols, row))
        import json
        doc["metadata"] = json.loads(doc["metadata"]) if doc["metadata"] else {}
        # Filtrar por servicios si se especificó
        if servicios:
            doc_servicios = doc["metadata"].get("servicios", [])
            if not any(s in doc_servicios for s in servicios):
                continue
        resultados.append(doc)

    return resultados


def obtener_caso_detalle(db: CAVADatabase, caso_id: int) -> Dict[str, Any]:
    """Obtener detalle completo de un caso de estudio."""
    row = db.conn.execute("SELECT * FROM documentos_conocimiento WHERE id = ? AND categoria = 'caso_estudio'", [caso_id]).fetchone()
    if not row:
        return {"error": "Caso no encontrado"}

    cols = [desc[0] for desc in db.conn.description]
    doc = dict(zip(cols, row))
    import json
    doc["metadata"] = json.loads(doc["metadata"]) if doc["metadata"] else {}
    return doc