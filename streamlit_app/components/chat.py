"""
Componente de chat con el agente CAVA.
Permite interactuar con el orquestador, investigador, director comercial y redactor.
"""

import streamlit as st
from src.agent.core import CAVAAgent


def _agent_badge(agente_nombre: str):
    """Renderizar badge del agente usando CSS (sin íconos Material dentro de HTML)."""
    color_map = {
        "orquestador": "#84cc16",
        "investigador": "#a5a9b8",
        "director_comercial": "#e8eaf2",
        "redactor": "#a5a9b8",
    }
    color = color_map.get(agente_nombre, "#a5a9b8")
    st.markdown(
        f'<span style="display:inline-flex; align-items:center; padding:0.3rem 0.8rem; '
        f'border-radius:999px; font-size:0.7rem; font-weight:700; margin-bottom:0.6rem; '
        f'text-transform:uppercase; letter-spacing:0.06em; background-color:#121826; '
        f'color:{color}; border:1px solid {color}; opacity:0.85;">{agente_nombre}</span>',
        unsafe_allow_html=True,
    )


def _reset_button(db):
    """Botón para reiniciar conversación."""
    if st.button("Reiniciar conversación", use_container_width=True, key="btn_reset_chat"):
        st.session_state.chat_history = []
        st.rerun()


def _build_lead_options(pipeline):
    """Construir opciones de lead desde el pipeline."""
    options = ["Nuevo lead (sin contexto)"] + [
        f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
        for o in pipeline
    ]
    return options


def _extract_oportunidad_id(selection):
    """Extraer oportunidad_id de la selección del selectbox."""
    if selection == "Nuevo lead (sin contexto)":
        return None
    try:
        return int(selection.split()[0].replace("#", ""))
    except Exception:
        return None


def _render_chat_history():
    """Mostrar historial de chat desde session_state."""
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                if msg["role"] == "assistant":
                    _agent_badge(msg.get("agente", "orquestador"))
                st.markdown(msg["content"])


def _process_message(agente, prompt, oportunidad_id):
    """Procesar mensaje con el agente y devolver resultado."""
    try:
        resultado = agente.procesar_mensaje(
            mensaje=prompt,
            oportunidad_id=oportunidad_id,
        )
    except Exception as e:
        resultado = {
            "respuesta": f"⚠️ Error procesando el mensaje: {e}",
            "agente_activo": "orquestador",
            "tools_usadas": [],
            "requiere_aprobacion": False,
        }
    return resultado


def _render_response(resultado):
    """Mostrar respuesta del agente con metadata."""
    respuesta = resultado["respuesta"]
    agente_activo = resultado.get("agente_activo", "orquestador")

    _agent_badge(agente_activo)
    st.markdown(respuesta)

    tools = resultado.get("tools_usadas", [])
    if tools:
        st.markdown(
            '<p style="color:#6b7280; font-size:0.75rem; margin-top:1rem;">'
            f'Tools: {", ".join(tools)}</p>',
            unsafe_allow_html=True,
        )
    if resultado.get("requiere_aprobacion"):
        st.markdown(
            '<p style="color:#f59e0b; font-size:0.75rem; margin-top:0.5rem;">'
            'Acción requiere aprobación humana</p>',
            unsafe_allow_html=True,
        )


def render_chat(agente: CAVAAgent):
    """
    Renderizar interfaz de chat con el agente.

    Args:
        agente: Instancia de CAVAAgent
    """
    st.markdown(
        '<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        "Chat con Agente Comercial</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="font-size:0.95rem; color:#6b7280; margin:0 0 2rem 0; text-align:center; font-weight:400;">'
        "Asistente comercial impulsado por IA — Investigación, pipeline y propuestas"
        "</div>",
        unsafe_allow_html=True,
    )

    # Inicializar historial en session_state
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Selector de oportunidad para contexto
    col1, col2 = st.columns([3, 1])
    with col1:
        try:
            pipeline = agente.db.obtener_pipeline()
        except Exception:
            pipeline = []

        lead_options = _build_lead_options(pipeline)
        lead_seleccionado = st.selectbox(
            "Contexto de oportunidad:",
            lead_options,
            key="lead_context",
        )
    with col2:
        _reset_button(None)

    # Extraer IDs si hay selección
    oportunidad_id = _extract_oportunidad_id(lead_seleccionado)

    # Mostrar historial
    _render_chat_history()

    # Input de chat
    if prompt := st.chat_input(
        "Escribe tu mensaje... (ej: 'Investiga TechFood', "
        "'Genera propuesta para opp #3', '¿Cómo va el pipeline?')"
    ):
        # Añadir mensaje usuario
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Procesar con agente
        with st.chat_message("assistant"):
            with st.spinner("Procesando..."):
                resultado = _process_message(agente, prompt, oportunidad_id)

            _render_response(resultado)

        # Añadir a historial
        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": resultado["respuesta"],
                "agente": resultado.get("agente_activo", "orquestador"),
            }
        )
