"""
Chat estilo Linear.app
Encabezado sobrio con gradiente focal sutil en area superior.
Badges minimalistas sin borde, iconos nativos de Streamlit solo donde funcionen.
Boton reinicio pequeno e indistinto hasta hover.
"""

import streamlit as st
from src.agent.core import CAVAAgent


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
# Respuesta del agente
# ============================================================
def _render_respuesta(res):
    agente_activo = res.get("agente_activo", "orquestador")
    respuesta = res["respuesta"]

    _badge(agente_activo)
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


def _procesar_mensaje(agente, prompt, oportunidad_id):
    try:
        resultado = agente.procesar_mensaje(mensaje=prompt, oportunidad_id=oportunidad_id)
    except Exception as e:
        resultado = {
            "respuesta": str(e),
            "agente_activo": "orquestador",
            "tools_usadas": [],
            "requiere_aprobacion": False,
        }
    return resultado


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

    col1, col2 = st.columns([9, 1])
    with col1:
        opciones = _build_lead_options(pipeline)
        seleccion = st.selectbox(
            "",
            opciones,
            placeholder="Seleccionar oportunidad...",
            label_visibility="collapsed",
            key="lead_context",
        )
    with col2:
        if st.button(":material/refresh:", key="btn_reiniciar", help="Reiniciar conversación"):
            st.session_state.chat_history = []
            st.rerun()

    return _extract_oportunidad_id(seleccion)


# ============================================================
# Historial y orquestador
# ============================================================
def _render_historial():
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                _badge(msg.get("agente", "orquestador"))
            st.markdown(msg["content"])


def render_chat(agente: CAVAAgent):
    _inject_css()
    _render_encabezado()

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    oportunidad_id = _render_contexto(agente)
    _render_historial()

    if prompt := st.chat_input("Escribe tu consulta...", key="ci"):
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
        })
