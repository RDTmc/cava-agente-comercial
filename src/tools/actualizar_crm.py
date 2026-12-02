"""
Tool: Actualizar CRM.
Modifica empresas, contactos, oportunidades, actividades en la base de datos.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from langchain_core.tools import tool
from src.rag.database import CAVADatabase


@tool
def actualizar_crm(
    db: CAVADatabase,
    accion: str,  # 'crear_empresa', 'actualizar_empresa', 'crear_oportunidad', 'actualizar_oportunidad', 'registrar_actividad'
    datos: Dict[str, Any],
    usuario: str = "agente"
) -> Dict[str, Any]:
    """
    Actualizar CRM con validaciones de autonomía (Green/Yellow/Red).

    ENTRADA:
        - accion: Tipo de operación ('crear_empresa', 'actualizar_empresa', 'crear_oportunidad', 'actualizar_oportunidad', 'registrar_actividad')
        - datos: Datos para la operación
        - usuario: Quién realiza la acción (para auditoría)

    SALIDA:
        Dict con resultado: exito (bool), resultado, autonomia, timestamp, o error.

    REGLA QUE ACTIVA: Cuando se necesita modificar datos del CRM (empresas, oportunidades, actividades).
    """
    # Validación de entrada
    if not accion:
        return {"error": "accion es requerido"}

    if not datos:
        return {"error": "datos es requerido"}

    # Determinar nivel de autonomía requerido
    autonomia = _determinar_autonomia(accion, datos)

    if autonomia["nivel"] == "ROJO" and not datos.get("aprobado_humano", False):
        return {
            "error": "Acción requiere autorización humana (nivel ROJO)",
            "autonomia": autonomia,
            "requiere_aprobacion": True
        }

    try:
        if accion == "crear_empresa":
            resultado = _crear_empresa(db, datos)
        elif accion == "actualizar_empresa":
            resultado = _actualizar_empresa(db, datos)
        elif accion == "crear_oportunidad":
            resultado = _crear_oportunidad(db, datos)
        elif accion == "actualizar_oportunidad":
            resultado = _actualizar_oportunidad(db, datos)
        elif accion == "registrar_actividad":
            resultado = _registrar_actividad(db, datos, usuario)
        else:
            return {"error": f"Acción no soportada: {accion}"}

        return {
            "exito": True,
            "resultado": resultado,
            "autonomia": autonomia,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        return {
            "exito": False,
            "error": str(e),
            "autonomia": autonomia
        }


def _determinar_autonomia(accion: str, datos: Dict) -> Dict:
    """Determinar nivel de autonomía según acción y parámetros."""
    # VERDE - Autónomo
    if accion in ["registrar_actividad", "crear_empresa"]:
        return {"nivel": "VERDE", "descripcion": "Ejecución autónoma"}

    # AMARILLO - Propone, humano aprueba
    if accion == "actualizar_oportunidad":
        cambios = datos.get("cambios", {})
        if "etapa" in cambios:
            return {"nivel": "AMARILLO", "descripcion": "Cambio de etapa requiere validación"}
        if "valor_estimado" in cambios:
            valor_anterior = datos.get("valor_anterior", 0)
            valor_nuevo = cambios["valor_estimado"]
            if valor_anterior > 0 and abs(valor_nuevo - valor_anterior) / valor_anterior > 0.2:
                return {"nivel": "AMARILLO", "descripcion": "Cambio >20% en valor estimado"}
        return {"nivel": "VERDE", "descripcion": "Actualización menor"}

    if accion == "crear_oportunidad":
        return {"nivel": "AMARILLO", "descripcion": "Nueva oportunidad requiere revisión"}

    # ROJO - Humano debe autorizar
    if accion == "actualizar_empresa" and datos.get("es_cliente") is True:
        return {"nivel": "ROJO", "descripcion": "Marcar como cliente requiere autorización"}

    return {"nivel": "VERDE", "descripcion": "Por defecto autónomo"}


def _crear_empresa(db: CAVADatabase, datos: Dict) -> Dict:
    """Crear nueva empresa."""
    # Validar campos requeridos
    if not datos.get("nombre"):
        raise ValueError("Campo 'nombre' es requerido")

    # Evitar duplicados: si ya existe la misma empresa (por RUT o nombre), no crear otra
    nombre = datos["nombre"].strip()
    existente = None
    if datos.get("rut"):
        existente = db.conn.execute(
            "SELECT id FROM empresas WHERE rut = ? LIMIT 1", [datos["rut"]]
        ).fetchone()
    if not existente:
        existente = db.conn.execute(
            "SELECT id FROM empresas WHERE lower(nombre) = lower(?) LIMIT 1", [nombre]
        ).fetchone()
    if existente:
        return {
            "empresa_id": existente[0],
            "accion": "ya_existia",
            "mensaje": f"Empresa '{nombre}' ya existe (id {existente[0]})",
        }

    empresa_id = db.insertar_empresa({
        "nombre": nombre,
        "rut": datos.get("rut"),
        "industria": datos.get("industria"),
        "tamaño": datos.get("tamaño"),
        "region": datos.get("region"),
        "ciudad": datos.get("ciudad"),
        "sitio_web": datos.get("sitio_web"),
        "linkedin_url": datos.get("linkedin_url"),
        "descripcion": datos.get("descripcion"),
        "fuente_origen": datos.get("fuente_origen", "agente"),
        "score_calidad": datos.get("score_calidad", 50),
    })

    return {"empresa_id": empresa_id, "accion": "creada"}


def _actualizar_empresa(db: CAVADatabase, datos: Dict) -> Dict:
    """Actualizar empresa existente."""
    empresa_id = datos.get("empresa_id")
    if not empresa_id:
        raise ValueError("empresa_id requerido")

    campos_permitidos = ["nombre", "industria", "tamaño", "region", "ciudad", "sitio_web",
                         "linkedin_url", "descripcion", "score_calidad", "es_cliente"]
    cambios = {k: v for k, v in datos.items() if k in campos_permitidos and k != "empresa_id"}

    if not cambios:
        return {"mensaje": "Sin cambios válidos"}

    # Construir UPDATE dinámico
    set_clause = ", ".join([f"{k} = ?" for k in cambios.keys()])
    params = list(cambios.values()) + [empresa_id]
    db.conn.execute(f"UPDATE empresas SET {set_clause}, fecha_actualizacion = CURRENT_TIMESTAMP WHERE id = ?", params)

    return {"empresa_id": empresa_id, "accion": "actualizada", "campos": list(cambios.keys())}


def _crear_oportunidad(db: CAVADatabase, datos: Dict) -> Dict:
    """Crear nueva oportunidad."""
    requeridos = ["empresa_id", "nombre"]
    for r in requeridos:
        if not datos.get(r):
            raise ValueError(f"Campo '{r}' es requerido")

    opp_id = db.insertar_oportunidad({
        "empresa_id": datos["empresa_id"],
        "contacto_id": datos.get("contacto_id"),
        "nombre": datos["nombre"],
        "etapa": datos.get("etapa", "nuevo"),
        "valor_estimado": datos.get("valor_estimado", 0),
        "probabilidad": datos.get("probabilidad", 10),
        "fecha_cierre_estimada": datos.get("fecha_cierre_estimada"),
        "descripcion": datos.get("descripcion"),
        "prioridad": datos.get("prioridad", "media"),
        "asignado_a": datos.get("asignado_a", "director_comercial"),
    })

    return {"oportunidad_id": opp_id, "accion": "creada"}


def _actualizar_oportunidad(db: CAVADatabase, datos: Dict) -> Dict:
    """Actualizar oportunidad existente."""
    oportunidad_id = datos.get("oportunidad_id")
    if not oportunidad_id:
        raise ValueError("oportunidad_id requerido")

    cambios = datos.get("cambios", {})
    if not cambios:
        return {"mensaje": "Sin cambios especificados"}

    # Guardar valor anterior para auditoría
    valor_anterior = None
    if "valor_estimado" in cambios:
        row = db.conn.execute("SELECT valor_estimado FROM oportunidades WHERE id = ?", [oportunidad_id]).fetchone()
        if row:
            valor_anterior = row[0]

    db.actualizar_etapa_oportunidad(oportunidad_id, **cambios)

    return {
        "oportunidad_id": oportunidad_id,
        "accion": "actualizada",
        "cambios": list(cambios.keys()),
        "valor_anterior": valor_anterior
    }


def _registrar_actividad(db: CAVADatabase, datos: Dict, usuario: str) -> Dict:
    """Registrar actividad/interacción."""
    requeridos = ["oportunidad_id", "tipo", "contenido"]
    for r in requeridos:
        if not datos.get(r):
            raise ValueError(f"Campo '{r}' es requerido")

    act_id = db.registrar_actividad({
        "oportunidad_id": datos["oportunidad_id"],
        "tipo": datos["tipo"],
        "asunto": datos.get("asunto", ""),
        "contenido": datos["contenido"],
        "direccion": datos.get("direccion", "saliente"),
        "autor": usuario,
        "metadata": json.dumps(datos.get("metadata", {})),
    })

    return {"actividad_id": act_id, "accion": "registrada"}
