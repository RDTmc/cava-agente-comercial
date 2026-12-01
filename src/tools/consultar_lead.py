"""
Tool: Consultar Lead/Empresa en CRM.
Obtiene información completa de una empresa, contactos y oportunidades asociadas.
"""

from typing import Dict, Any, Optional, List
from langchain_core.tools import tool
from src.rag.database import CAVADatabase


@tool
def consultar_lead(
    db: CAVADatabase,
    lead_id: int = None,
    empresa_id: int = None,
    oportunidad_id: int = None,
    nombre_empresa: str = None
) -> Dict[str, Any]:
    """
    Consultar lead/empresa por ID o nombre.

    ENTRADA:
        - lead_id: ID del lead (alias de empresa_id)
        - empresa_id: ID de la empresa
        - oportunidad_id: ID de la oportunidad (para buscar empresa relacionada)
        - nombre_empresa: Nombre parcial de la empresa para búsqueda difusa

    SALIDA:
        Dict con empresa, contactos, oportunidades, actividades_recientes,
        historial_cliente, devoluciones_previas_90d, prioridad_score y resumen.

    REGLA QUE ACTIVA: Siempre que se necesite información de un lead/empresa.
    """
    # Validación de entrada
    if not any([lead_id, empresa_id, oportunidad_id, nombre_empresa]):
        return {"error": "No se especificó lead_id, empresa_id, oportunidad_id ni nombre_empresa"}

    # Resolver ID de empresa
    eid = empresa_id or lead_id

    if not eid and oportunidad_id:
        # Buscar empresa a través de oportunidad
        row = db.conn.execute(
            "SELECT empresa_id FROM oportunidades WHERE id = ?", [oportunidad_id]
        ).fetchone()
        if row:
            eid = row[0]

    if not eid and nombre_empresa:
        # Búsqueda difusa por nombre
        rows = db.conn.execute("""
            SELECT id FROM empresas
            WHERE nombre ILIKE ?
            ORDER BY score_calidad DESC
            LIMIT 1
        """, [f"%{nombre_empresa}%"]).fetchall()
        if rows:
            eid = rows[0][0]

    if not eid:
        return {"error": "No se especificó lead_id, empresa_id, oportunidad_id ni nombre_empresa"}

    # Obtener empresa
    empresa = db.obtener_empresa(eid)
    if not empresa:
        return {"error": f"Empresa #{eid} no encontrada"}

    # Obtener contactos
    contactos = [db._row_to_dict(r) for r in db.conn.execute("""
        SELECT * FROM contactos WHERE empresa_id = ? ORDER BY es_decisor DESC
    """, [eid]).fetchall()]

    # Obtener oportunidades
    oportunidades = [db._row_to_dict(r) for r in db.conn.execute("""
        SELECT * FROM oportunidades WHERE empresa_id = ? ORDER BY fecha_creacion DESC
    """, [eid]).fetchall()]

    # Obtener actividades recientes (últimas 10)
    actividades = []
    for opp in oportunidades:
        acts = db.obtener_actividades_oportunidad(opp["id"])
        actividades.extend(acts[:3])  # 3 por oportunidad
    actividades.sort(key=lambda x: x["fecha_actividad"], reverse=True)
    actividades = actividades[:10]

    # Calcular score de prioridad
    prioridad_score = _calcular_prioridad(empresa, oportunidades)

    # Historial del cliente (memoria episódica relacionada con esta empresa)
    # TODO: Poblar desde memoria_episodica filtrando por empresa_id en entrada/salida
    historial_cliente = []
    devoluciones_previas_90d = 0

    return {
        "empresa": empresa,
        "contactos": contactos,
        "oportunidades": oportunidades,
        "actividades_recientes": actividades,
        "historial_cliente": historial_cliente,
        "devoluciones_previas_90d": devoluciones_previas_90d,
        "prioridad_score": prioridad_score,
        "resumen": _generar_resumen(empresa, contactos, oportunidades)
    }


def _calcular_prioridad(empresa: Dict, oportunidades: List[Dict]) -> Dict:
    """Calcular score de prioridad comercial."""
    score = empresa.get("score_calidad", 50)

    # Ajustar por tamaño
    tamaño_bonus = {"pequeña": 0, "mediana": 10, "grande": 20}
    score += tamaño_bonus.get(empresa.get("tamaño", ""), 0)

    # Ajustar por oportunidades activas
    opp_activas = [o for o in oportunidades if o["etapa"] not in ("cerrado_ganado", "cerrado_perdido")]
    if opp_activas:
        max_valor = max(o["valor_estimado"] for o in opp_activas)
        if max_valor > 50_000_000:
            score += 15
        elif max_valor > 15_000_000:
            score += 10
        else:
            score += 5

        # Etapa más avanzada
        etapa_orden = {"nuevo": 1, "contactado": 2, "reunion": 3, "propuesta": 4, "negociacion": 5}
        max_etapa = max(etapa_orden.get(o["etapa"], 0) for o in opp_activas)
        score += max_etapa * 3

    return {
        "score_total": min(score, 100),
        "nivel": "ALTA" if score >= 70 else "MEDIA" if score >= 40 else "BAJA",
        "factores": {
            "score_base": empresa.get("score_calidad", 50),
            "bonus_tamaño": tamaño_bonus.get(empresa.get("tamaño", ""), 0),
            "bonus_oportunidades": len(opp_activas) * 5,
            "bonus_etapa": max_etapa * 3 if opp_activas else 0
        }
    }


def _generar_resumen(empresa: Dict, contactos: List, oportunidades: List) -> str:
    """Generar resumen textual para el agente."""
    decisores = [c for c in contactos if c.get("es_decisor")]
    opp_activas = [o for o in oportunidades if o["etapa"] not in ("cerrado_ganado", "cerrado_perdido")]

    return (
        f"{empresa['nombre']} ({empresa['industria']}, {empresa['tamaño']}, {empresa['region']}) | "
        f"Score: {empresa.get('score_calidad', 0)} | "
        f"Contactos: {len(contactos)} ({len(decisores)} decisores) | "
        f"Oportunidades activas: {len(opp_activas)} | "
        f"Valor pipeline: ${sum(o['valor_estimado'] for o in opp_activas):,.0f}"
    )