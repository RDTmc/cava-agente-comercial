"""
Tool: Generar Propuesta Comercial.
Crea propuestas desde plantillas con variables personalizadas.
"""

from typing import Dict, Any, Optional
from datetime import datetime
from langchain_core.tools import tool
from src.rag.database import CAVADatabase
from src.rag.embeddings import get_embeddings


@tool
def generar_propuesta(
    db: CAVADatabase,
    oportunidad_id: int,
    plantilla_id: int = 1,  # Propuesta Branding Estándar
    variables_extra: Dict[str, Any] = None,
    guardar_como_nueva: bool = True
) -> Dict[str, Any]:
    """
    Generar propuesta comercial desde plantilla.

    ENTRADA:
        - oportunidad_id: ID de la oportunidad (requerido)
        - plantilla_id: ID de plantilla a usar (default: 1 = Branding)
        - variables_extra: Variables adicionales para personalizar
        - guardar_como_nueva: Si True, guarda como nueva versión en BD

    SALIDA:
        Dict con propuesta generada: propuesta_id, oportunidad_id, version, titulo,
        contenido_markdown, contenido_html, variables_usadas, monto_total, estado.

    REGLA QUE ACTIVA: Cuando se necesita generar una propuesta comercial para una oportunidad.
    """
    # Validación de entrada
    if not oportunidad_id:
        return {"error": "oportunidad_id es requerido"}

    # 1. Obtener datos de oportunidad, empresa, contacto
    opp_row = db.conn.execute("""
        SELECT o.*, e.nombre as empresa_nombre, e.industria, e.tamaño, e.region,
               c.nombre as contacto_nombre, c.cargo, c.email as contacto_email
        FROM oportunidades o
        JOIN empresas e ON o.empresa_id = e.id
        LEFT JOIN contactos c ON o.contacto_id = c.id
        WHERE o.id = ?
    """, [oportunidad_id]).fetchone()

    if not opp_row:
        return {"error": f"Oportunidad #{oportunidad_id} no encontrada"}

    cols = [desc[0] for desc in db.conn.description]
    opp = dict(zip(cols, opp_row))

    # 2. Obtener plantilla
    plantilla_row = db.conn.execute("SELECT * FROM plantillas WHERE id = ?", [plantilla_id]).fetchone()
    if not plantilla_row:
        return {"error": f"Plantilla #{plantilla_id} no encontrada"}

    plant_cols = [desc[0] for desc in db.conn.description]
    plantilla = dict(zip(plant_cols, plantilla_row))

    # 3. Preparar variables de sustitución
    variables = _construir_variables(opp, plantilla.get("variables", {}))
    if variables_extra:
        variables.update(variables_extra)

    # 4. Renderizar plantilla
    contenido_md = _renderizar_plantilla(plantilla["contenido_markdown"], variables)

    # 5. Generar HTML simple
    contenido_html = _markdown_a_html(contenido_md)

    # 6. Calcular monto si no está en variables
    monto = variables.get("monto_total", opp.get("valor_estimado", 0))

    # 7. Guardar en BD si solicitado
    propuesta_id = None
    if guardar_como_nueva:
        # Obtener versión actual
        version_row = db.conn.execute(
            "SELECT MAX(version) FROM propuestas WHERE oportunidad_id = ?", [oportunidad_id]
        ).fetchone()
        version = (version_row[0] or 0) + 1

        propuesta_id = db.conn.execute("""
            INSERT INTO propuestas (oportunidad_id, version, titulo, contenido_markdown, contenido_html, estado, monto_total)
            VALUES (?, ?, ?, ?, ?, 'borrador', ?) RETURNING id
        """, [oportunidad_id, version, f"Propuesta {opp['empresa_nombre']} v{version}", contenido_md, contenido_html, monto]).fetchone()[0]

    return {
        "propuesta_id": propuesta_id,
        "oportunidad_id": oportunidad_id,
        "version": version if guardar_como_nueva else None,
        "titulo": f"Propuesta {opp['empresa_nombre']}",
        "contenido_markdown": contenido_md,
        "contenido_html": contenido_html,
        "variables_usadas": variables,
        "monto_total": monto,
        "estado": "borrador"
    }


def _construir_variables(opp: Dict, variables_plantilla: Dict) -> Dict:
    """Construir diccionario de variables para plantilla."""
    # Variables base desde oportunidad/empresa
    vars_base = {
        "empresa": opp.get("empresa_nombre", ""),
        "industria": opp.get("industria", ""),
        "tamaño": opp.get("tamaño", ""),
        "region": opp.get("region", ""),
        "contacto_nombre": opp.get("contacto_nombre", "Equipo directivo"),
        "contacto_cargo": opp.get("cargo", ""),
        "contacto_email": opp.get("contacto_email", ""),
        "oportunidad_nombre": opp.get("nombre", ""),
        "valor_estimado": opp.get("valor_estimado", 0),
        "monto_total": opp.get("valor_estimado", 0),
        "fecha_hoy": datetime.now().strftime("%d de %B de %Y"),
        "mi_nombre": "Patricio",
        "mi_cargo": "Director CAVA Estudio",
    }

    # Mapear variables esperadas por la plantilla
    if isinstance(variables_plantilla, str):
        import json
        try:
            variables_plantilla = json.loads(variables_plantilla)
        except Exception:
            variables_plantilla = {}

    # Valores por defecto para variables comunes
    defaults = {
        "objetivo_principal": "fortalecer su posicionamiento de marca y aumentar ventas",
        "cuotas": 3,
        "proximos_pasos": "1. Reunión de kickoff\n2. Investigación y diagnóstico\n3. Presentación de 3 conceptos\n4. Refinamiento y entrega final",
        "asunto": f"Propuesta comercial para {opp.get('empresa_nombre', 'su empresa')}",
        "fecha_ultima_interaccion": "nuestra última conversación",
        "tema": "branding y packaging",
        "contenido_personalizado": "Hemos preparado una propuesta adaptada a sus necesidades.",
        "dias_disponibles": "martes y jueves de 10:00 a 12:00",
        "cliente": opp.get("empresa_nombre", ""),
        "proyecto_titulo": opp.get("nombre", ""),
        "cliente_descripcion": f"Empresa del sector {opp.get('industria', '')} con {opp.get('tamaño', '')} empleados.",
        "reto": "Diferenciarse en mercado competitivo y comunicar valor único.",
        "solucion": "Estrategia de marca integral + packaging diferenciador.",
        "resultados": "Incremento estimado 25% en brand awareness y 15% en intención de compra.",
        "testimonio": "Trabajar con CAVA transformó nuestra marca.",
        "contacto_testimonio": "Gerente de Marketing",
        "cargo_testimonio": "Cliente referencial",
    }

    # Combinar: plantilla espera estas keys, usar base > defaults > vacío
    resultado = {}
    for key in set(list(vars_base.keys()) + list(defaults.keys()) + list(variables_plantilla.keys())):
        resultado[key] = vars_base.get(key, defaults.get(key, ""))

    return resultado


def _renderizar_plantilla(template: str, variables: Dict) -> str:
    """Sustituir variables {{key}} en plantilla."""
    import re
    resultado = template
    for key, value in variables.items():
        placeholder = f"{{{{{key}}}}}"
        resultado = resultado.replace(placeholder, str(value))
    return resultado


def _markdown_a_html(markdown: str) -> str:
    """Conversión simple Markdown a HTML (básica)."""
    import re
    html = markdown
    # Headers
    html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
    # Bold
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    # Lists
    html = re.sub(r'^- (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)
    html = re.sub(r'(<li>.*</li>)', r'<ul>\1</ul>', html, flags=re.DOTALL)
    # Paragraphs
    html = re.sub(r'\n\n', '</p><p>', html)
    html = f'<p>{html}</p>'
    return html
