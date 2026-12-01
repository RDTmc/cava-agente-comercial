"""
Tool: Notificar Cliente.
Envía comunicaciones (email real vía Gmail, WhatsApp simulado) a clientes y leads.
Registra la actividad en CRM.
"""

from typing import Dict, Any, Optional
from datetime import datetime
import json
import smtplib
from email.message import EmailMessage
from langchain_core.tools import tool
from src.rag.database import CAVADatabase
from config.settings import GMAIL_ADDRESS, GMAIL_APP_PASSWORD


@tool
def notificar_cliente(
    db: CAVADatabase,
    oportunidad_id: Optional[int] = None,
    canal: str = "email",  # 'email', 'whatsapp', 'linkedin'
    tipo_mensaje: str = "seguimiento",  # 'seguimiento', 'propuesta', 'reactivacion', 'personalizado'
    plantilla_id: int = None,
    variables: Dict[str, Any] = None,
    asunto: str = None,
    contenido: str = None,
    requiere_aprobacion: bool = False,
    aprobado_humano: bool = False
) -> Dict[str, Any]:
    """
    Enviar notificación a cliente/lead.

    ENTRADA:
        - oportunidad_id: ID de la oportunidad (requerido)
        - canal: Canal de envío ('email', 'whatsapp', 'linkedin')
        - tipo_mensaje: Tipo de mensaje predefinido
        - plantilla_id: ID de plantilla personalizada
        - variables: Variables para plantilla
        - asunto: Asunto (si no usa plantilla)
        - contenido: Contenido (si no usa plantilla)
        - requiere_aprobacion: Si True, requiere aprobación humana
        - aprobado_humano: Si True, ya fue aprobado

    SALIDA:
        Dict con resultado del envío: enviado (bool), actividad_id, canal, destinatario, mensaje_id, timestamp.
        Si canal='email' y hay credenciales de Gmail configuradas, el envío es real vía SMTP.

    REGLA QUE ACTIVA: Cuando se necesita comunicar con un cliente (seguimiento, propuesta, reactivación).
    """
    # Validar oportunidad_id requerido
    if oportunidad_id is None:
        return {
            "enviado": False,
            "error": "Se requiere oportunidad_id para notificar al cliente",
            "requiere_aprobacion": False,
        }

    # Verificar autonomía
    if requiere_aprobacion and not aprobado_humano:
        return {
            "enviado": False,
            "error": "Mensaje requiere aprobación humana (nivel AMARILLO/ROJO)",
            "requiere_aprobacion": True,
            "nivel_autonomia": "AMARILLO" if canal == "email" else "ROJO"
        }

    # Obtener datos de oportunidad y contacto
    opp_data = _obtener_datos_oportunidad(db, oportunidad_id)
    if not opp_data:
        return {"enviado": False, "error": f"Oportunidad #{oportunidad_id} no encontrada"}

    # Construir mensaje
    if plantilla_id:
        mensaje = _construir_desde_plantilla(db, plantilla_id, variables or {}, opp_data)
    elif tipo_mensaje in ["seguimiento", "propuesta", "reactivacion"]:
        mensaje = _construir_mensaje_predefinido(tipo_mensaje, opp_data, variables or {})
    else:
        if not asunto or not contenido:
            return {"enviado": False, "error": "Se requiere asunto y contenido o plantilla/tipo_mensaje"}
        mensaje = {"asunto": asunto, "contenido": contenido}

    # Enviar según canal
    if canal == "email" and GMAIL_ADDRESS and GMAIL_APP_PASSWORD:
        resultado_envio = _enviar_email_real(
            destinatario=opp_data.get("contacto_email"),
            asunto=mensaje.get("asunto", "CAVA Estudio"),
            contenido=mensaje.get("contenido", "")
        )
    else:
        resultado_envio = _simular_envio(canal, opp_data, mensaje)

    # Registrar actividad en CRM
    act_id = db.registrar_actividad({
        "oportunidad_id": oportunidad_id,
        "tipo": f"email_{'saliente' if canal == 'email' else 'enviado'}",
        "asunto": mensaje.get("asunto", ""),
        "contenido": mensaje.get("contenido", "")[:500],
        "direccion": "saliente",
        "autor": "agente_notificaciones",
        "metadata": json.dumps({
            "canal": canal,
            "tipo_mensaje": tipo_mensaje,
            "plantilla_id": plantilla_id,
            "resultado_envio": resultado_envio
        })
    })

    return {
        "enviado": resultado_envio["exito"],
        "actividad_id": act_id,
        "canal": canal,
        "destinatario": opp_data.get("contacto_email"),
        "mensaje_id": resultado_envio.get("mensaje_id"),
        "timestamp": datetime.now().isoformat()
    }


def _enviar_email_real(destinatario: str, asunto: str, contenido: str) -> Dict[str, Any]:
    """
    Enviar email real vía SMTP de Gmail.

    Requiere GMAIL_ADDRESS y GMAIL_APP_PASSWORD configurados en variables de entorno.
    """
    if not destinatario:
        return {
            "exito": False,
            "error": "No hay destinatario de email",
            "proveedor": "Gmail SMTP"
        }

    try:
        msg = EmailMessage()
        msg["From"] = GMAIL_ADDRESS
        msg["To"] = destinatario
        msg["Subject"] = asunto
        msg.set_content(contenido)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as servidor:
            servidor.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            servidor.send_message(msg)

        return {
            "exito": True,
            "mensaje_id": f"gmail_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "proveedor": "Gmail SMTP",
            "destinatario": destinatario,
            "latencia_ms": 0
        }

    except smtplib.SMTPAuthenticationError as e:
        return {
            "exito": False,
            "error": f"Error de autenticación Gmail: {str(e)}",
            "proveedor": "Gmail SMTP"
        }
    except smtplib.SMTPException as e:
        return {
            "exito": False,
            "error": f"Error SMTP Gmail: {str(e)}",
            "proveedor": "Gmail SMTP"
        }
    except Exception as e:
        return {
            "exito": False,
            "error": f"Error enviando email: {str(e)}",
            "proveedor": "Gmail SMTP"
        }


def _obtener_datos_oportunidad(db: CAVADatabase, oportunidad_id: int) -> Dict:
    """Obtener datos completos para notificación."""
    row = db.conn.execute("""
        SELECT o.*, e.nombre as empresa_nombre, e.industria,
               c.nombre as contacto_nombre, c.cargo, c.email as contacto_email,
               c.linkedin_url, c.telefono
        FROM oportunidades o
        JOIN empresas e ON o.empresa_id = e.id
        LEFT JOIN contactos c ON o.contacto_id = c.id
        WHERE o.id = ?
    """, [oportunidad_id]).fetchone()

    if not row:
        return None

    cols = [desc[0] for desc in db.conn.description]
    return dict(zip(cols, row))


def _construir_desde_plantilla(db: CAVADatabase, plantilla_id: int, variables: Dict, opp_data: Dict) -> Dict:
    """Construir mensaje desde plantilla de BD."""
    row = db.conn.execute("SELECT * FROM plantillas WHERE id = ?", [plantilla_id]).fetchone()
    if not row:
        raise ValueError(f"Plantilla #{plantilla_id} no encontrada")

    cols = [desc[0] for desc in db.conn.description]
    plantilla = dict(zip(cols, row))

    # Variables base
    vars_base = {
        "contacto_nombre": opp_data.get("contacto_nombre", "Estimado/a"),
        "empresa_nombre": opp_data.get("empresa_nombre", ""),
        "mi_nombre": "Patricio",
        "mi_cargo": "Director CAVA Estudio",
        "oportunidad_nombre": opp_data.get("nombre", ""),
    }
    vars_base.update(variables)

    import re
    contenido = plantilla["contenido_markdown"]
    for key, value in vars_base.items():
        contenido = contenido.replace(f"{{{{{key}}}}}", str(value))

    # Extraer asunto si está en primera línea
    lines = contenido.split('\n')
    asunto = ""
    if lines[0].startswith("Asunto:"):
        asunto = lines[0].replace("Asunto:", "").strip()
        contenido = '\n'.join(lines[1:])

    return {"asunto": asunto or f"CAVA Estudio - {opp_data.get('empresa_nombre')}", "contenido": contenido.strip()}


def _construir_mensaje_predefinido(tipo: str, opp_data: Dict, variables: Dict) -> Dict:
    """Construir mensaje usando plantillas predefinidas."""
    contacto = opp_data.get("contacto_nombre", "Equipo")
    empresa = opp_data.get("empresa_nombre", "su empresa")

    plantillas = {
        "seguimiento": {
            "asunto": f"Seguimiento: {opp_data.get('nombre', 'nuestra conversación')} - CAVA Estudio",
            "contenido": f"""Hola {contacto},

Te escribo para dar seguimiento a nuestra conversación sobre {variables.get('tema', 'branding y packaging')} para {empresa}.

{variables.get('contenido_personalizado', 'Quedo atento a tus comentarios para avanzar.')}

¿Te parece bien agendar una llamada breve de 15 min? Disponible {variables.get('dias_disponibles', 'martes y jueves 10-12h')}.

Saludos,
Patricio - Director CAVA Estudio"""
        },
        "propuesta": {
            "asunto": f"Propuesta comercial para {empresa} - CAVA Estudio",
            "contenido": f"""Hola {contacto},

Adjunto encontrarás la propuesta comercial para {opp_data.get('nombre', 'el proyecto')} que conversamos.

La propuesta incluye:
- Diagnóstico y estrategia de marca
- Identidad visual y aplicaciones
- Packaging (si aplica)
- Cronograma e inversión

Quedo disponible para revisar dudas y ajustes. ¿Te parece bien agendar una llamada para revisarla juntos?

Saludos,
Patricio - Director CAVA Estudio"""
        },
        "reactivacion": {
            "asunto": f"Novedades para {empresa} - CAVA Estudio",
            "contenido": f"""Hola {contacto},

Hace un tiempo conversamos sobre {variables.get('tema_anterior', 'branding/packaging')} para {empresa}.

Quería compartirte que hemos tenido novedades relevantes: {variables.get('novedad', 'nuevos casos de éxito en tu industria')}.

{variables.get('gancho', 'Creo que podría ser valioso retomar la conversación.')}

¿Tienes 10 min esta semana para ponernos al día?

Saludos,
Patricio - Director CAVA Estudio"""
        }
    }

    return plantillas.get(tipo, plantillas["seguimiento"])


def _simular_envio(canal: str, opp_data: Dict, mensaje: Dict) -> Dict:
    """
    Simular envío de mensaje.
    En producción: integrar con Gmail API, WhatsApp Business API, LinkedIn API.
    """
    import uuid

    simulaciones = {
        "email": {
            "exito": True,
            "mensaje_id": f"msg_{uuid.uuid4().hex[:12]}",
            "proveedor": "Gmail API (simulado)",
            "destinatario": opp_data.get("contacto_email"),
            "latencia_ms": 200
        },
        "whatsapp": {
            "exito": True,
            "mensaje_id": f"wa_{uuid.uuid4().hex[:12]}",
            "proveedor": "WhatsApp Business API (simulado)",
            "destinatario": opp_data.get("telefono"),
            "latencia_ms": 500
        },
        "linkedin": {
            "exito": True,
            "mensaje_id": f"li_{uuid.uuid4().hex[:12]}",
            "proveedor": "LinkedIn API (simulado)",
            "destinatario": opp_data.get("linkedin_url"),
            "latencia_ms": 800
        }
    }

    return simulaciones.get(canal, {"exito": False, "error": f"Canal no soportado: {canal}"})
