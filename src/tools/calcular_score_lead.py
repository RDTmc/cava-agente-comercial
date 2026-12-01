"""
Tool: Calcular Score de Lead (ICP).
Calcula el score de prioridad comercial de un lead basado en reglas oficiales
de CAVA almacenadas en la tabla politicas_comerciales.
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import tool
from src.rag.database import CAVADatabase


@tool
def calcular_score_lead(
    db: CAVADatabase,
    empresa_id: int
) -> Dict[str, Any]:
    """
    Calcular score de lead (ICP) basado en reglas oficiales de CAVA.

    ENTRADA:
        - empresa_id: ID de la empresa a evaluar (requerido)

    SALIDA:
        Dict con:
        - empresa_id: int
        - score_total: int (0-100)
        - nivel: str ('ALTA', 'MEDIA', 'BAJA')
        - factores: dict con desglose del cálculo
        - reglas_aplicadas: list de reglas de politicas_comerciales usadas

    REGLA QUE ACTIVA: Cuando se necesita priorizar un lead para decidir
    a qué empresa contactar primero.
    """
    if not empresa_id:
        return {"error": "empresa_id es requerido"}

    # Obtener empresa
    empresa = db.obtener_empresa(empresa_id)
    if not empresa:
        return {"error": f"Empresa #{empresa_id} no encontrada"}

    # Obtener políticas de scoring activas
    politicas = _obtener_politicas_scoring(db)

    # Obtener oportunidades activas de la empresa
    oportunidades = [db._row_to_dict(r) for r in db.conn.execute("""
        SELECT * FROM oportunidades WHERE empresa_id = ? 
        AND etapa NOT IN ('cerrado_ganado', 'cerrado_perdido')
        ORDER BY fecha_creacion DESC
    """, [empresa_id]).fetchall()]

    # Calcular score
    score = 0
    factores = {}
    reglas_aplicadas = []

    # 1. Score base (score_calidad de la empresa)
    score_base = empresa.get("score_calidad", 50) or 50
    score += score_base
    factores["score_base"] = score_base
    reglas_aplicadas.append("score_calidad_base")

    # 2. Bonus por tamaño
    tamaño = empresa.get("tamaño", "") or ""
    bonus_tamaño = _obtener_valor_politica(politicas, "scoring_icp", f"bonus_tamaño_{tamaño}", 0)
    try:
        bonus_tamaño = int(bonus_tamaño)
    except (ValueError, TypeError):
        bonus_tamaño = 0
    score += bonus_tamaño
    factores["bonus_tamaño"] = bonus_tamaño
    if bonus_tamaño > 0:
        reglas_aplicadas.append(f"bonus_tamaño_{tamaño}")

    # 3. Bonus por industria
    industria = empresa.get("industria", "") or ""
    bonus_industria = _obtener_valor_politica(politicas, "scoring_icp", f"bonus_industria_{industria.lower().replace(' ', '_')}", 0)
    try:
        bonus_industria = int(bonus_industria)
    except (ValueError, TypeError):
        bonus_industria = 0
    score += bonus_industria
    factores["bonus_industria"] = bonus_industria
    if bonus_industria > 0:
        reglas_aplicadas.append(f"bonus_industria_{industria}")

    # 4. Bonus por fuente de origen
    fuente = empresa.get("fuente_origen", "") or ""
    bonus_fuente = _obtener_valor_politica(politicas, "scoring_icp", f"bonus_fuente_{fuente}", 0)
    try:
        bonus_fuente = int(bonus_fuente)
    except (ValueError, TypeError):
        bonus_fuente = 0
    score += bonus_fuente
    factores["bonus_fuente"] = bonus_fuente
    if bonus_fuente > 0:
        reglas_aplicadas.append(f"bonus_fuente_{fuente}")

    # 5. Bonus por oportunidades activas
    opp_activas = [o for o in oportunidades if o.get("etapa") not in ("cerrado_ganado", "cerrado_perdido")]
    if opp_activas:
        bonus_opp = _obtener_valor_politica(politicas, "scoring_icp", "bonus_oportunidad_activa", 0)
        try:
            bonus_opp = int(bonus_opp)
        except (ValueError, TypeError):
            bonus_opp = 0
        score += bonus_opp * len(opp_activas)
        factores["bonus_oportunidades"] = bonus_opp * len(opp_activas)
        reglas_aplicadas.append("bonus_oportunidad_activa")

        # 6. Bonus por etapa más avanzada
        etapa_orden = {"nuevo": 1, "contactado": 2, "reunion": 3, "propuesta": 4, "negociacion": 5}
        max_etapa = max(etapa_orden.get(o.get("etapa", "nuevo"), 0) for o in opp_activas)
        if max_etapa >= 4:  # propuesta o negociacion
            bonus_etapa_key = "bonus_etapa_propuesta" if max_etapa == 4 else "bonus_etapa_negociacion"
            bonus_etapa = _obtener_valor_politica(politicas, "scoring_icp", bonus_etapa_key, 0)
            try:
                bonus_etapa = int(bonus_etapa)
            except (ValueError, TypeError):
                bonus_etapa = 0
            score += bonus_etapa * max_etapa
            factores["bonus_etapa"] = bonus_etapa * max_etapa
            reglas_aplicadas.append(bonus_etapa_key)

        # 7. Bonus por valor estimado
        max_valor = max(float(o.get("valor_estimado") or 0) for o in opp_activas)
        umbral_50m = _obtener_valor_politica(politicas, "umbral_prioridad", "alto_valor", 50000000)
        try:
            umbral_50m = float(umbral_50m)
        except (ValueError, TypeError):
            umbral_50m = 50000000

        if max_valor > umbral_50m:
            bonus_valor = _obtener_valor_politica(politicas, "scoring_icp", "bonus_valor_mayor_50m", 0)
            try:
                bonus_valor = int(bonus_valor)
            except (ValueError, TypeError):
                bonus_valor = 0
            score += bonus_valor
            factores["bonus_valor_alto"] = bonus_valor
            reglas_aplicadas.append("bonus_valor_mayor_50m")
        else:
            umbral_15m = 15000000
            if max_valor > umbral_15m:
                bonus_valor = _obtener_valor_politica(politicas, "scoring_icp", "bonus_valor_mayor_15m", 0)
                try:
                    bonus_valor = int(bonus_valor)
                except (ValueError, TypeError):
                    bonus_valor = 0
                score += bonus_valor
                factores["bonus_valor_medio_alto"] = bonus_valor
                reglas_aplicadas.append("bonus_valor_mayor_15m")

    # Capping a 100
    score_total = min(score, 100)

    # Determinar nivel
    score_alta = _obtener_valor_politica(politicas, "scoring_icp", "score_prioridad_alta", 70)
    score_media = _obtener_valor_politica(politicas, "scoring_icp", "score_prioridad_media", 40)
    try:
        score_alta = int(score_alta)
    except (ValueError, TypeError):
        score_alta = 70
    try:
        score_media = int(score_media)
    except (ValueError, TypeError):
        score_media = 40

    if score_total >= score_alta:
        nivel = "ALTA"
    elif score_total >= score_media:
        nivel = "MEDIA"
    else:
        nivel = "BAJA"

    return {
        "empresa_id": empresa_id,
        "empresa_nombre": empresa.get("nombre", ""),
        "score_total": score_total,
        "nivel": nivel,
        "factores": factores,
        "reglas_aplicadas": reglas_aplicadas,
        "oportunidades_activas": len(opp_activas),
        "valor_pipeline": sum(float(o.get("valor_estimado") or 0) for o in opp_activas)
    }


def _obtener_politicas_scoring(db: CAVADatabase) -> List[Dict]:
    """Obtener todas las políticas de scoring activas."""
    try:
        filas = db.conn.execute("""
            SELECT categoria, clave, valor FROM politicas_comerciales
            WHERE activa = TRUE
        """).fetchall()
        cols = [desc[0] for desc in db.conn.description]
        return [dict(zip(cols, f)) for f in filas]
    except Exception:
        return []


def _obtener_valor_politica(
    politicas: List[Dict],
    categoria: str,
    clave: str,
    default: Any
) -> Any:
    """Buscar el valor de una política específica."""
    for p in politicas:
        if p.get("categoria") == categoria and p.get("clave") == clave:
            return p.get("valor", default)
    return default
