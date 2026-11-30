"""
Componente de chat con el agente CAVA.
Permite interactuar con el orquestador, investigador, director comercial y redactor.
"""

import streamlit as st
from src.agent.core import CAVAAgent

# ============================================================
# Inyectar CSS para corregir botón de reset
# ============================================================
def _inject_chat_css():
    """CSS que limita el botón de reinicio al ancho de su columna."""
    st.markdown(
        """
        <style>
        /* Limita botones dentro de columnas estrechas en chat */
        [data-testid="stColumn"] > div > .stButton > button {
            width: 100% !important;
            font-size: 0.75rem !important;
            padding: 0.4rem 0.6rem !important;
            min-height: 32px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# Badges del agente (sin íconos, solo texto + CSS)
# ============================================================
def _agent_badge(agente_nombre: str):
    """Badge del agente con colores según rol."""
    color_map = {
        "orquestador": "#84cc16",
        "investigador": "#60a5fa",
        "director_comercial": "#f59e0b",
        "redactor": "#c084fc",
    }
    color = color_map.get(agente_nombre, "#a5a9b8")
    st.markdown(
        f'<span style="display:inline-flex; align-items:center; padding:0.25rem 0.7rem; '
        f'border-radius:999px; font-size:0.65rem; font-weight:700; margin-bottom:0.5rem; '
        f'text-transform:uppercase; letter-spacing:0.06em; background-color:#121826; '
        f'color:{color}; border:1px solid {color}; opacity:0.85;">{agente_nombre}</span>',
        unsafe_allow_html=True,
    )


# ============================================================
# Helpers puros
# ============================================================
def _build_lead_options(pipeline):
    """Construir opciones de lead desde el pipeline."""
    options = ["Ninguna — contexto general"] + [
        f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
        for o in pipeline
    ]
    return options


def _extract_oportunidad_id(selection):
    """Extraer oportunidad_id de la selección del selectbox."""
    if selection == "Ninguna — contexto general":
        return None
    try:
        return int(selection.split()[0].replace("#", ""))
    except Exception:
        return None


# ============================================================
# Renderizado de respuestas
# ============================================================
def _render_response(resultado):
    """Mostrar respuesta del agente con metadata profesional."""
    respuesta = resultado["respuesta"]
    agente_activo = resultado.get("agente_activo", "orquestador")

    # Badge del agente activo
    _agent_badge(agente_activo)

    # Contenido principal
    st.markdown(respuesta)

    # Metadata de tools usadas (solo si hay)
    tools = resultado.get("tools_usadas", [])
    if tools:
        st.markdown(
            '<div style="margin-top:0.75rem;padding-top:0.5rem;border-top:1px solid #1e293b;">'
            '<span style="font-size:0.6rem;font-weight:600;color:#6b7280;text-transform:uppercase;'
            'letter-spacing:0.08em;">Procesamiento</span><br>'
            f'<span style="font-size:0.7rem;color:#a5a9b8;">{", ".join(tools)}</span>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Indicador de aprobación humana
    if resultado.get("requiere_aprobacion"):
        st.warning("Esta acción requiere tu validación antes de ejecutarse.")


# ============================================================
# Componentes de UI del chat
# ============================================================
def _render_header():
    """Encabezado del chat — headline comercial fuerte + subtítulo."""
    st.markdown(
        '<div style="text-align:center;margin-bottom:0.25rem;">'
        '<span style="font-size:1.5rem;">:material/speed:</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="font-size:1.8rem;font-weight:800;letter-spacing:-0.03em;color:#e8eaf2;margin:0 0 0.35rem 0;text-align:center;line-height:1.1;">'
        "Chat Comercial CAVA"
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="font-size:0.85rem;color:#6b7280;margin:0 0 0.15rem 0;text-align:center;font-weight:500;">'
        '¿Cuánto dejaste de ganar esta semana por no dar seguimiento?'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="font-size:0.75rem;color:#3a4558;margin:0 0 1.75rem 0;text-align:center;">'
        'Inglés, francés, portugués. Marca, packaging, branding. Tu equipo no lo hace todo — este sí.'
        '</div>',
        unsafe_allow_html=True,
    )


def _render_context_selector(agente):
    """Selector de oportunidad + botón reset en una misma fila."""
    try:
        pipeline = agente.db.obtener_pipeline()
    except Exception:
        pipeline = []

    lead_options = _build_lead_options(pipeline)
    lead_seleccionado = st.selectbox(
        "",
        lead_options,
        placeholder="Selecciona una oportunidad para contexto...",
        label_visibility="collapsed",
        key="lead_context",
    )

    # Botón de reset con estilo discreto
    if st.button(
        ":material/refresh: Reiniciar",
        use_container_width=True,
        key="btn_reset_chat",
        type="secondary",
    ):
        st.session_state.chat_history = []
        st.rerun()

    return _extract_oportunidad_id(lead_seleccionado)


def _render_chat_history():
    """Mostrar historial de mensajes."""
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                _agent_badge(msg.get("agente", "orquestador"))
            st.markdown(msg["content"])


def _process_message(agente, prompt, oportunidad_id):
    """Procesar mensaje con el agente, devolviendo resultado seguro."""
    try:
        resultado = agente.procesar_mensaje(
            mensaje=prompt,
            oportunidad_id=oportunidad_id,
        )
    except Exception as e:
        resultado = {
            "respuesta": f"Error procesando el mensaje: {e}",
            "agente_activo": "orquestador",
            "tools_usadas": [],
            "requiere_aprobacion": False,
        }
    return resultado


# ============================================================
# Orquestador principal
# ============================================================
def render_chat(agente: CAVAAgent):
    """Renderizar interfaz completa de chat."""
    _inject_chat_css()
    _render_header()

    # Historial inicial
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Contexto + reset
    oportunidad_id = _render_context_selector(agente)

    # Historial
    _render_chat_history()

    # Input de usuario
    if prompt := st.chat_input(
        "Escribe tu consulta...",
        key="chat_input",
    ):
        # Mensaje del usuario
        st.session_state.chat_history.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        # Respuesta del agente
        with st.chat_message("assistant"):
            with st.spinner(":material/hourglass_empty: Procesando..."):
                resultado = _process_message(agente, prompt, oportunidad_id)
            _render_response(resultado)

        # Guardar en historial
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": resultado["respuesta"],
            "agente": resultado.get("agente_activo", "orquestador"),
        })
