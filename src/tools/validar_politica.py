"""
Tool: Validar Política.
Verifica que propuestas, acciones o decisiones cumplan políticas internas de CAVA.
"""

from typing import Dict, Any, List
from langchain_core.tools import tool
from src.rag.database import CAVADatabase


@tool
def validar_politica(
    db: CAVADatabase,
    tipo_validacion: str,  # 'propuesta', 'descuento', 'alcance', 'terminos', 'contrato'
    datos: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Validar cumplimiento de políticas comerciales.

    ENTRADA:
        - tipo_validacion: Tipo de validación ('propuesta', 'descuento', 'alcance', 'terminos', 'contrato')
        - datos: Datos a validar (propuesta, oportunidad, etc.)

    SALIDA:
        Dict con resultado: valido (bool), advertencias, errores, recomendaciones.

    REGLA QUE ACTIVA: Cuando se necesita validar una propuesta, descuento, alcance, términos o contrato.
    """
    # Validación de entrada
    if not tipo_validacion:
        return {"valido": False, "error": "tipo_validacion es requerido"}

    validadores = {
        "propuesta": _validar_propuesta,
        "descuento": _validar_descuento,
        "alcance": _validar_alcance,
        "terminos": _validar_terminos,
        "contrato": _validar_contrato,
    }

    if tipo_validacion not in validadores:
        return {"valido": False, "error": f"Tipo de validación no soportado: {tipo_validacion}"}

    return validadores[tipo_validacion](db, datos)


def _validar_propuesta(db: CAVADatabase, datos: Dict) -> Dict:
    """Validar propuesta comercial completa."""
    advertencias = []
    errores = []
    recomendaciones = []

    monto = datos.get("monto_total", 0)
    oportunidad_id = datos.get("oportunidad_id")

    # Obtener política de descuentos desde BD
    politicas = _obtener_politicas_descuento(db)

    # 1. Validar descuento si aplica
    if "descuento_porcentaje" in datos:
        desc = datos["descuento_porcentaje"]
        max_desc = politicas.get("max_descuento_sin_aprobacion", 10)
        if desc > max_desc:
            errores.append(f"Descuento {desc}% excede máximo sin aprobación ({max_desc}%)")
        elif desc > max_desc * 0.7:
            advertencias.append(f"Descuento {desc}% cercano al límite de aprobación")

    # 2. Validar monto mínimo por tipo de proyecto
    minimos = {"branding": 8_000_000, "packaging": 5_000_000, "brand_starter": 5_000_000}
    tipo = datos.get("tipo_proyecto", "branding")
    if monto < minimos.get(tipo, 5_000_000):
        advertencias.append(f"Monto ${monto:,.0f} bajo mínimo sugerido para {tipo} (${minimos[tipo]:,.0f})")

    # 3. Validar términos de pago
    cuotas = datos.get("cuotas", 3)
    if cuotas > politicas.get("max_cuotas_sin_aprobacion", 6):
        errores.append(f"Cuotas ({cuotas}) excede máximo sin aprobación ({politicas['max_cuotas_sin_aprobacion']})")

    # 4. Validar vigencia
    vigencia_dias = datos.get("vigencia_dias", 30)
    if vigencia_dias > 60:
        advertencias.append(f"Vigencia {vigencia_dias} días > 60 días recomendados")

    # 5. Validar alcance vs fee
    entregables = datos.get("entregables", [])
    if len(entregables) > 10 and monto < 30_000_000:
        advertencias.append("Muchos entregables para fee bajo - riesgo de scope creep")

    return {
        "valido": len(errores) == 0,
        "advertencias": advertencias,
        "errores": errores,
        "recomendaciones": recomendaciones,
        "politicas_aplicadas": list(politicas.keys())
    }


def _validar_descuento(db: CAVADatabase, datos: Dict) -> Dict:
    """Validar descuento específico."""
    descuento = datos.get("descuento_porcentaje", 0)
    monto_original = datos.get("monto_original", 0)
    oportunidad_id = datos.get("oportunidad_id")

    politicas = _obtener_politicas_descuento(db)
    max_sin_aprob = politicas.get("max_descuento_sin_aprobacion", 10)
    max_con_aprob = politicas.get("max_descuento_con_aprobacion", 25)

    errores = []
    advertencias = []

    if descuento > max_con_aprob:
        errores.append(f"Descuento {descuento}% excede máximo absoluto ({max_con_aprob}%)")
    elif descuento > max_sin_aprob:
        errores.append(f"Descuento {descuento}% requiere aprobación de gerencia (límite auto: {max_sin_aprob}%)")
    elif descuento > max_sin_aprob * 0.8:
        advertencias.append(f"Descuento {descuento}% cerca del límite de auto-autorización")

    # Verificar si cliente es cuenta clave (enterprise)
    if oportunidad_id:
        row = db.conn.execute("""
            SELECT e.tamaño FROM oportunidades o
            JOIN empresas e ON o.empresa_id = e.id
            WHERE o.id = ?
        """, [oportunidad_id]).fetchone()
        if row and row[0] == "grande":
            # Cuentas grandes pueden tener descuentos marco
            advertencias.append("Cliente enterprise - verificar acuerdo marco vigente")

    return {
        "valido": len(errores) == 0,
        "advertencias": advertencias,
        "errores": errores,
        "limite_auto": max_sin_aprob,
        "limite_absoluto": max_con_aprob
    }


def _validar_alcance(db: CAVADatabase, datos: Dict) -> Dict:
    """Validar que el alcance esté dentro de lo cotizado."""
    entregables_cotizados = datos.get("entregables_cotizados", [])
    entregables_solicitados = datos.get("entregables_solicitados", [])

    extras = [e for e in entregables_solicitados if e not in entregables_cotizados]
    faltantes = [e for e in entregables_cotizados if e not in entregables_solicitados]

    advertencias = []
    errores = []

    if extras:
        advertencias.append(f"Entregables extra no cotizados: {', '.join(extras)}. Requiere change order.")
    if faltantes:
        advertencias.append(f"Entregables cotizados no incluidos: {', '.join(faltantes)}")

    return {
        "valido": len(errores) == 0,
        "advertencias": advertencias,
        "errores": errores,
        "entregables_extra": extras,
        "entregables_faltantes": faltantes
    }


def _validar_terminos(db: CAVADatabase, datos: Dict) -> Dict:
    """Validar términos y condiciones."""
    advertencias = []
    errores = []

    # Propiedad intelectual
    if not datos.get("ip_transferida", True):
        errores.append("Propiedad intelectual no transferida al cliente - revisar cláusula")

    # Confidencialidad
    if not datos.get("confidencialidad", True):
        advertencias.append("Sin cláusula de confidencialidad explícita")

    # Revisiones
    max_revisiones = datos.get("max_revisiones", 2)
    if max_revisiones > 2:
        advertencias.append(f"Máximo {max_revisiones} revisiones - estándar CAVA son 2 por fase")

    # Cancelación
    if not datos.get("clausula_cancelacion", True):
        advertencias.append("Falta cláusula de cancelación")

    return {
        "valido": len(errores) == 0,
        "advertencias": advertencias,
        "errores": errores
    }


def _validar_contrato(db: CAVADatabase, datos: Dict) -> Dict:
    """Validar contrato completo (propuesta + términos + legales)."""
    # Combinar validaciones
    resultados = []
    for validador in ["propuesta", "terminos", "alcance"]:
        if validador in datos:
            resultados.append(validar_politica(db, validador, datos[validador]))

    todos_errores = [e for r in resultados for e in r.get("errores", [])]
    todas_advertencias = [w for r in resultados for w in r.get("advertencias", [])]

    return {
        "valido": len(todos_errores) == 0,
        "advertencias": todas_advertencias,
        "errores": todos_errores,
        "sub_validaciones": resultados
    }


def _obtener_politicas_descuento(db: CAVADatabase) -> Dict:
    """Obtener políticas de descuento desde BD (tabla documentos_conocimiento categoria='politica')."""
    # Por ahora hardcoded, en producción leer de BD
    return {
        "max_descuento_sin_aprobacion": 10,
        "max_descuento_con_aprobacion": 25,
        "max_cuotas_sin_aprobacion": 6,
        "requiere_aprobacion_gerencia": True,
        "cuentas_clave_excepcion": True
    }