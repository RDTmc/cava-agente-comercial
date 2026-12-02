"""
Chat estilo Linear.app
Encabezado sobrio con gradiente focal sutil en area superior.
Badges minimalistas sin borde, iconos nativos de Streamlit solo donde funcionen.
Boton reinicio pequeno e indistinto hasta hover.
Banner de decision con color por agente activo.
Expander de trace/razonamiento con JSON completo.
Exportacion a PDF de conversaciones.
Casos de ejemplo en sidebar.
"""

import json
import streamlit as st
from datetime import datetime
from src.agent.core import CAVAAgent
from src.agent.streaming_handler import stream_handler

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from io import BytesIO
    _REPORTLAB_DISPONIBLE = True
except Exception:
    _REPORTLAB_DISPONIBLE = False


# ============================================================
# CSS inyectado — ajustes finos del area de chat
# ============================================================
def _inject_css():
    """CSS que refina el area de contenido del chat."""
    st.markdown(
        """
        <style>
        /* Mensajes de chat sin fondo */
        [data-testid="stChatMessage"] {
            background-color: transparent !important;
            border: none !important;
        }
        [data-testid="stChatMessageContent"] {
            background-color: transparent !important;
            border: none !important;
            padding: 0 !important;
        }
        /* Input mas sutil */
        [data-testid="stChatInput"] textarea {
            font-size: 0.8125rem !important;
            color: #9ca3af !important;
        }
        [data-testid="stChatInput"][aria-label="User message input"] {
            border: 1px solid rgba(255, 255, 255, 0.06) !important;
            border-radius: 8px !important;
            transition: border-color 0.15s ease !important;
        }
        [data-testid="stChatInput"][aria-label="User message input"]:hover {
            border-color: rgba(255, 255, 255, 0.1) !important;
        }
        /* Boton secundario de reinicio */
        [data-testid="stColumn"] > div > .stButton > button[type="secondary"] {
            background-color: transparent !important;
            border: none !important;
            color: #4b5060 !important;
            font-size: 1.125rem !important;
            padding: 4px 6px !important;
            min-height: auto !important;
            line-height: 1 !important;
            transition: color 0.15s ease !important;
        }
        [data-testid="stColumn"] > div > .stButton > button[type="secondary"]:hover {
            color: #ffffff !important;
            background-color: rgba(255, 255, 255, 0.05) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# Badges agente — flat, sin borde exterior (estilo Linear pill)
# ============================================================
def _badge(agente_nombre):
    color_map = {
        "orquestador": "#7cc016",
        "investigador": "#4dabf7",
        "director_comercial": "#ffa94d",
        "redactor": "#b197fc",
    }
    color = color_map.get(agente_nombre, "#9ca3af")
    st.markdown(
        f'<span style="display:inline-block;padding:3px 10px;border-radius:6px;'
        f'font-size:0.625rem;font-weight:500;color:{color};background-color:'
        f'{color}15;margin-bottom:6px;">{agente_nombre}</span>',
        unsafe_allow_html=True,
    )


# ============================================================
# Helpers puros
# ============================================================
def _build_lead_options(pipeline):
    opciones = ["Ninguna — contexto general"] + [
        f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
        for o in pipeline
    ]
    return opciones


def _extract_oportunidad_id(sel):
    if sel == "Ninguna — contexto general":
        return None
    try:
        return int(sel.split()[0].replace("#", ""))
    except Exception:
        return None


# ============================================================
# Constantes y helpers de banner de decisión
# ============================================================
COLOR_AGENTE = {
    "orquestador": "#7cc016",
    "investigador": "#4dabf7",
    "director_comercial": "#ffa94d",
    "redactor": "#b197fc",
}


def _banner_decision(agente_nombre: str, razon: str, confianza: float = None):
    """Banner de decisión con color por agente activo (estilo Linear pill)."""
    color = COLOR_AGENTE.get(agente_nombre, "#9ca3af")
    confianza_txt = f" (confianza: {confianza:.0%})" if confianza is not None else ""
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:8px;'
        f'background:{color};color:#fff;border-radius:6px;padding:8px 12px;'
        f'margin-bottom:10px;font-size:0.875rem;font-weight:600;">'
        f'<span style="display:inline-block;width:8px;height:8px;border-radius:50%;'
        f'background:#fff;"></span>'
        f'<span>{agente_nombre.replace("_", " ").title()}</span>'
        f'<span style="margin-left:auto;font-size:0.75rem;opacity:0.9;">'
        f'{razon}{confianza_txt}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ============================================================
# Exportación a PDF de conversaciones
# ============================================================
def _exportar_pdf(chat_history):
    """Genera un PDF con el historial de la conversación."""
    if not _REPORTLAB_DISPONIBLE:
        return None

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=2 * cm, bottomMargin=2 * cm,
        leftMargin=2 * cm, rightMargin=2 * cm,
        title="CAVA Chat — Conversación",
    )

    styles = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "titulo", parent=styles["Title"],
        fontSize=16, textColor=colors.HexColor("#121826"),
        spaceAfter=12,
    )
    estilo_cuerpo = ParagraphStyle(
        "cuerpo", parent=styles["Normal"],
        fontSize=9.5, leading=13, textColor=colors.HexColor("#121826"),
        spaceAfter=8,
    )
    estilo_agente = ParagraphStyle(
        "agente", parent=styles["Normal"],
        fontSize=8.5, leading=11,
        textColor=colors.HexColor("#6b7280"),
        spaceBefore=6, spaceAfter=2,
    )

    story = []
    story.append(Paragraph("CAVA Chat — Reporte de conversación", estilo_titulo))
    story.append(Spacer(1, 6))

    for msg in chat_history:
        rol = msg["role"].upper()
        contenido = msg["content"]
        agente = msg.get("agente", "")
        if rol == "USER":
            story.append(Paragraph("USUARIO", estilo_agente))
            story.append(Paragraph(contenido, estilo_cuerpo))
        elif rol == "ASSISTANT":
            nombre_agente = agente.replace("_", " ").title() if agente else "Asistente"
            story.append(Paragraph(f"ASISTENTE — {nombre_agente}", estilo_agente))
            story.append(Paragraph(contenido, estilo_cuerpo))

    doc.build(story)
    return buf.getvalue()


def _render_respuesta(res):
    agente_activo = res.get("agente_activo", "orquestador")
    respuesta = res["respuesta"]

    # Banner de decisión con color por agente
    razon = res.get("razon_decision", "")
    confianza = res.get("confianza_decision", None)
    _banner_decision(agente_activo, razon, confianza)

    st.markdown(respuesta)

    tools = res.get("tools_usadas", [])
    if tools:
        st.markdown(
            f'<div style="margin-top:6px;padding-top:4px;border-top:1px solid rgba(255,255,255,0.04);'
            f'font-size:0.625rem;color:#4b5060;">{", ".join(tools)}</div>',
            unsafe_allow_html=True,
        )

    if res.get("requiere_aprobacion"):
        st.info("Esta accion requiere tu validacion antes de ejecutarse.")

    # Expander de trace/razonamiento con JSON completo
    with st.expander("Trace de ejecucion", expanded=False):
        trace = {
            "agente_activo": agente_activo,
            "tools_usadas": tools,
            "requiere_aprobacion": res.get("requiere_aprobacion", False),
            "razon_decision": razon,
            "confianza_decision": confianza,
            "tokens_entrada": res.get("tokens_entrada", 0),
            "tokens_salida": res.get("tokens_salida", 0),
            "latencia_ms": res.get("latencia_ms", 0),
            "estado": res.get("estado", {}),
        }
        st.json(trace)
        # Bloque de texto con botón de copiar nativo de Streamlit
        import json as _json
        st.code(
            _json.dumps(trace, ensure_ascii=False, indent=2, default=str),
            language="json",
        )


def _procesar_mensaje(agente, prompt, oportunidad_id):
    try:
        with st.spinner("Escribiendo..."):
            resultado = agente.procesar_mensaje(mensaje=prompt, oportunidad_id=oportunidad_id, origen="chat")
    except Exception as e:
        resultado = {
            "respuesta": str(e),
            "agente_activo": "orquestador",
            "tools_usadas": [],
            "requiere_aprobacion": False,
        }

    # Asegurar campos de trace para el banner y expander
    resultado.setdefault("razon_decision", "")
    resultado.setdefault("confianza_decision", None)
    resultado.setdefault("tokens_entrada", 0)
    resultado.setdefault("tokens_salida", 0)
    resultado.setdefault("latencia_ms", 0)
    resultado.setdefault("estado", {})

    return resultado


# ============================================================
# Exportación de trazas (historial de memoria episódica)
# ============================================================
def _exportar_traces(agente: CAVAAgent):
    """Genera un reporte de trazas de ejecución del agente."""
    try:
        stats = agente.obtener_estadisticas()
    except Exception as e:
        st.error(f"Error cargando trazas: {e}")
        return

    st.divider()
    st.markdown(
        '<span style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;">Trazas de Ejecución del Agente</span>',
        unsafe_allow_html=True,
    )

    # Métricas de trazas
    cols = st.columns(4)
    total_ejec = sum(s.get("total_ejecuciones", 0) for s in stats.values())
    total_exito = sum(s.get("tasa_exito", 0) * s.get("total_ejecuciones", 0) for s in stats.values())
    tasa_global = (total_exito / total_ejec * 100) if total_ejec > 0 else 0

    with cols[0]:
        st.metric("Total Ejecuciones", total_ejec)
    with cols[1]:
        st.metric("Tasa Éxito Global", f"{tasa_global:.1f}%")
    with cols[2]:
        st.metric("Agentes", len(stats))
    with cols[3]:
        total_tokens = sum(s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0) for s in stats.values())
        st.metric("Tokens Totales", f"{total_tokens:,}")

    # Historial reciente por agente
    st.markdown(
        '<span style="font-size:0.6875rem;color:#9ca3af;margin-top:8px;">'
        'Historial por Agente</span>',
        unsafe_allow_html=True,
    )

    for agente_nombre, s in stats.items():
        with st.expander(f"{agente_nombre.title()} — {s.get('total_ejecuciones', 0)} ejecuciones", expanded=False):
            c1, c2, c3 = st.columns(3)
            with c1:
                st.caption("Latencia Promedio")
                st.write(f"{s.get('latencia_promedio_ms', 0):.0f} ms")
            with c2:
                st.caption("Tasa Éxito")
                st.write(f"{s.get('tasa_exito', 0) * 100:.1f}%")
            with c3:
                st.caption("Tokens")
                st.write(f"{s.get('total_tokens_entrada', 0) + s.get('total_tokens_salida', 0):,}")

    # Botón para exportar trazas a JSON
    if st.button("Exportar Trazas a JSON", key="btn_export_traces"):
        datos_traces = {
            "fecha_exportacion": datetime.now().isoformat(),
            "metricas_globales": {
                "total_ejecuciones": total_ejec,
                "tasa_exito_global": tasa_global,
                "total_tokens": total_tokens,
            },
            "por_agente": stats,
        }
        st.download_button(
            label="Descargar Trazas JSON",
            data=json.dumps(datos_traces, ensure_ascii=False, indent=2),
            file_name=f"cava_traces_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            key="btn_descargar_traces",
        )



# ============================================================
# Encabezado del chat — linea Linear
# ============================================================
def _render_encabezado():
    # Gradiente focal sutil en la zona superior (fondo, no sobre texto)
    st.markdown(
        '<div style="position:absolute;top:-40px;left:0;right:0;height:200px;'
        'background:radial-gradient(ellipse at 50% -10%, rgba(124,192,22,0.06) 0%, transparent 60%);'
        'pointer-events:none;z-index:-1;"></div>',
        unsafe_allow_html=True,
    )

    # Titulo limpio, sin adornos laterales pesados
    st.markdown(
        '<div style="font-size:1.5rem;font-weight:700;color:#fff;'
        'letter-spacing:-0.02em;margin:0 0 6px 0;">'
        "CAVA Chat</div>",
        unsafe_allow_html=True,
    )

    # Headline comercial directo
    st.markdown(
        '<p style="font-size:0.8125rem;color:#9ca3af;margin:0 0 4px 0;line-height:1.5;">'
        "Cada lead sin respuesta es una venta para tu competencia."
        "</p>",
        unsafe_allow_html=True,
    )

    # Sublinea breve descriptiva
    st.markdown(
        '<p style="font-size:0.6875rem;color:#4b5060;margin:0 0 16px 0;">'
        "Investigación · Propuestas · Pipeline integrado"
        "</p>",
        unsafe_allow_html=True,
    )


# ============================================================
# Contexto + reinicio
# ============================================================
def _render_contexto(agente):
    try:
        pipeline = agente.db.obtener_pipeline()
    except Exception:
        pipeline = []

    # Casos de ejemplo en sidebar
    with st.sidebar:
        st.divider()
        st.caption("Casos de ejemplo")
        ejemplos = [
            "Investiga empresa Bimbo para primer contacto",
            "¿Cómo va el pipeline hoy?",
            "Genera propuesta para oportunidad 1",
            "Reactiva leads fríos de más de 30 días",
        ]
        for i, ej in enumerate(ejemplos):
            if st.button(ej, key=f"ejemplo_{i}", use_container_width=True):
                st.session_state["ejemplo_seleccionado"] = ej
                st.rerun()

        st.divider()
        st.caption("Herramientas")
        if st.session_state.chat_history:
            if st.button("Ver Trazas del Agente", key="btn_ver_traces_sidebar", use_container_width=True, help="Ver historial de ejecuciones y métricas del agente"):
                st.session_state["mostrar_traces"] = True
            if st.session_state.get("mostrar_traces", False):
                if st.button("Ocultar Trazas", key="btn_ocultar_traces_sidebar", use_container_width=True):
                    st.session_state["mostrar_traces"] = False
                    st.rerun()
                # Mostrar trazas directamente en el sidebar
                try:
                    stats = agente.obtener_estadisticas()
                    total_ejec = sum(s.get("total_ejecuciones", 0) for s in stats.values())
                    total_exito = sum(s.get("tasa_exito", 0) * s.get("total_ejecuciones", 0) for s in stats.values())
                    tasa_global = (total_exito / total_ejec * 100) if total_ejec > 0 else 0
                    
                    st.markdown(
                        '<span style="font-size:0.6875rem;color:#9ca3af;margin-top:8px;">'
                        'Trazas de Ejecución</span>',
                        unsafe_allow_html=True,
                    )
                    
                    cols = st.columns(3)
                    with cols[0]:
                        st.caption("Total Ejecuciones")
                        st.write(total_ejec)
                    with cols[1]:
                        st.caption("Tasa Éxito Global")
                        st.write(f"{tasa_global:.1f}%")
                    with cols[2]:
                        total_tokens = sum(s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0) for s in stats.values())
                        st.caption("Tokens Totales")
                        st.write(f"{total_tokens:,}")
                    
                    st.markdown(
                        '<span style="font-size:0.6875rem;color:#9ca3af;margin-top:8px;">'
                        'Por Agente</span>',
                        unsafe_allow_html=True,
                    )
                    
                    for agente_nombre, s in stats.items():
                        with st.expander(f"{agente_nombre.title()} — {s.get('total_ejecuciones', 0)} ejecuciones", expanded=False):
                            c1, c2 = st.columns(2)
                            with c1:
                                st.caption("Latencia Promedio")
                                st.write(f"{s.get('latencia_promedio_ms', 0):.0f} ms")
                            with c2:
                                st.caption("Tasa Éxito")
                                st.write(f"{s.get('tasa_exito', 0) * 100:.1f}%")
                except Exception as e:
                    st.error(f"Error cargando trazas: {e}")

    col1, col2 = st.columns([9, 1])
    with col1:
        opciones = _build_lead_options(pipeline)
        seleccion = st.selectbox(
            "Oportunidad de contexto",
            opciones,
            label_visibility="collapsed",
            key="lead_context",
        )
    with col2:
        if st.button(":material/refresh:", key="btn_reiniciar", help="Reiniciar conversación"):
            st.session_state.chat_history = []
            st.session_state.pop("ejemplo_seleccionado", None)
            st.rerun()

    # Si se seleccionó un ejemplo, usarlo como prompt
    ejemplo = st.session_state.pop("ejemplo_seleccionado", None)
    if ejemplo:
        return _extract_oportunidad_id(seleccion), ejemplo

    return _extract_oportunidad_id(seleccion), None


# ============================================================
# Historial y orquestador
# ============================================================
def _render_historial():
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                _badge(msg.get("agente", "orquestador"))
                razon = msg.get("razon_decision", "")
                confianza = msg.get("confianza_decision", None)
                if razon:
                    _banner_decision(msg.get("agente", "orquestador"), razon, confianza)
                tools = msg.get("tools_usadas", [])
                if tools:
                    st.markdown(
                        f'<div style="margin-top:6px;padding-top:4px;border-top:1px solid rgba(255,255,255,0.04);'
                        f'font-size:0.625rem;color:#4b5060;">{", ".join(tools)}</div>',
                        unsafe_allow_html=True,
                    )
            st.markdown(msg["content"])


def render_chat(agente: CAVAAgent):
    _inject_css()
    _render_encabezado()

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    resultado_contexto = _render_contexto(agente)
    if isinstance(resultado_contexto, tuple):
        oportunidad_id, ejemplo_texto = resultado_contexto
    else:
        oportunidad_id = resultado_contexto
        ejemplo_texto = None

    _render_historial()

    # Boton de exportar PDF (solo si hay historial y reportlab disponible)
    if st.session_state.chat_history and _REPORTLAB_DISPONIBLE:
        col_export, col_spacer = st.columns([1, 6])
        with col_export:
            pdf_bytes = _exportar_pdf(st.session_state.chat_history)
            if pdf_bytes:
                st.download_button(
                    label="Descargar PDF",
                    data=pdf_bytes,
                    file_name="cava_chat_conversacion.pdf",
                    mime="application/pdf",
                    key="btn_export_pdf",
                    help="Descargar la conversación como PDF",
                )

    # Usar ejemplo si se seleccionó uno, de lo contrario usar el input del chat
    if ejemplo_texto:
        prompt = ejemplo_texto
    else:
        prompt = None

    if prompt := st.chat_input("Escribe tu consulta...", key="ci") or ejemplo_texto:
        if ejemplo_texto:
            # Limpiar el ejemplo después de usarlo
            pass
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner():
                resultado = _procesar_mensaje(agente, prompt, oportunidad_id)
            _render_respuesta(resultado)

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": resultado["respuesta"],
            "agente": resultado.get("agente_activo", "orquestador"),
            "razon_decision": resultado.get("razon_decision", ""),
            "confianza_decision": resultado.get("confianza_decision", None),
            "tools_usadas": resultado.get("tools_usadas", []),
        })
