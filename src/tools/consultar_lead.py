"""
Tool: Consultar Lead/Empresa en CRM.
Obtiene información completa de una empresa, contactos y oportunidades asociadas.
"""

from typing import Dict, Any, Optional, List
from langchain_core.tools import tool
from src.rag.database import CAVADatabase
from src.tools.calcular_score_lead import calcular_score_lead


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
        historial_cliente, devoluciones_previas_90d, prioridad_score (score ICP oficial)
        y resumen.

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

    # Calcular score ICP oficial usando reglas de politicas_comerciales
    score_resultado = calcular_score_lead.func(db, empresa_id=eid)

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
        "prioridad_score": score_resultado,
        "resumen": _generar_resumen(empresa, contactos, oportunidades, score_resultado)
    }


def _generar_resumen(empresa: Dict, contactos: List, oportunidades: List, score_resultado: Dict) -> str:
    """Generar resumen textual para el agente."""
    decisores = [c for c in contactos if c.get("es_decisor")]
    opp_activas = [o for o in oportunidades if o.get("etapa") not in ("cerrado_ganado", "cerrado_perdido")]

    return (
        f"{empresa['nombre']} ({empresa['industria']}, {empresa['tamaño']}, {empresa['region']}) | "
        f"Score ICP: {score_resultado.get('score_total', 0)} ({score_resultado.get('nivel', 'BAJA')}) | "
        f"Contactos: {len(contactos)} ({len(decisores)} decisores) | "
        f"Oportunidades activas: {len(opp_activas)} | "
        f"Valor pipeline: ${sum(float(o.get('valor_estimado') or 0) for o in opp_activas):,.0f}"
    )
