"""
Componente de chat con el agente CAVA.
Permite interactuar con el orquestador, investigador, director comercial y redactor.
"""

import streamlit as st
from src.agent.core import CAVAAgent
from streamlit_app.utils.icons import icon


def _agent_badge(agente_nombre: str):
    """Renderizar badge del agente con ícono Material (solo en markdown, funciona)."""
    icono_map = {
        "orquestador": "cpu",
        "investigador": "search",
        "director_comercial": "work",
        "redactor": "edit",
    }
    icono = icon(icono_map.get(agente_nombre, "circle"))
    color_map = {
        "orquestador": "#84cc16",
        "investigador": "#e8eaf2",
        "director_comercial": "#e8eaf2",
        "redactor": "#e8eaf2",
    }
    color = color_map.get(agente_nombre, "#e8eaf2")
    st.markdown(
        f'<span style="display:inline-flex; align-items:center; gap:0.5rem; padding:0.35rem 0.9rem; '
        f'border-radius:999px; font-size:0.75rem; font-weight:600; margin-bottom:0.75rem; '
        f'text-transform:uppercase; letter-spacing:0.05em; background-color:#1a2233; '
        f'color:{color}; border:1px solid {color};">{icono} {agente_nombre.upper()}</span>',
        unsafe_allow_html=True,
    )


def render_chat(agente: CAVAAgent):
    """
    Renderizar interfaz de chat con el agente.

    Args:
        agente: Instancia de CAVAAgent
    """
    st.markdown(
        f'<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        f'{icon("message")} Chat con Agente Comercial</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="font-size:1rem; color:#a5a9b8; margin:0 0 2rem 0; text-align:center; font-weight:400;">'
        "Asistente comercial impulsado por IA — Investigación, pipeline y propuestas"
        "</div>",
        unsafe_allow_html=True,
    )

    # Inicializar historial en session_state
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Selector de lead/oportunidad para contexto
    col1, col2 = st.columns([3, 1])
    with col1:
        try:
            pipeline = agente.db.obtener_pipeline()
        except Exception:
            pipeline = []

        lead_options = ["Nuevo lead (sin contexto)"] + [
            f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
            for o in pipeline
        ]
        lead_seleccionado = st.selectbox(
            "Contexto de oportunidad:", lead_options, key="lead_context"
        )
    with col2:
        if st.button(
            f"{icon('refresh')} Reiniciar conversación",
            use_container_width=True,
            key="btn_reset_chat",
        ):
            st.session_state.chat_history = []
            st.rerun()

    # Extraer IDs si hay selección
    lead_id = None
    oportunidad_id = None
    if lead_seleccionado != "Nuevo lead (sin contexto)":
        try:
            oportunidad_id = int(lead_seleccionado.split()[0].replace("#", ""))
        except Exception:
            pass

    # Mostrar historial
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                if msg["role"] == "assistant":
                    _agent_badge(msg.get("agente", "orquestador"))
                st.markdown(msg["content"])

    # Input de chat
    if prompt := st.chat_input(
        "Escribe tu mensaje... (ej: 'Investiga la empresa TechFood Chile', "
        "'Genera propuesta para opp #3', '¿Cómo va el pipeline?')"
    ):
        # Añadir mensaje usuario
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Procesar con agente
        with st.chat_message("assistant"):
            with st.spinner("Procesando..."):
                try:
                    resultado = agente.procesar_mensaje(
                        mensaje=prompt,
                        lead_id=lead_id,
                        oportunidad_id=oportunidad_id,
                    )
                except Exception as e:
                    resultado = {
                        "respuesta": f"⚠️ Error procesando el mensaje: {e}",
                        "agente_activo": "orquestador",
                        "tools_usadas": [],
                        "requiere_aprobacion": False,
                    }

            respuesta = resultado["respuesta"]
            agente_activo = resultado.get("agente_activo", "orquestador")

            _agent_badge(agente_activo)
            st.markdown(respuesta)

            # Mostrar metadata si hay tools usadas
            tools = resultado.get("tools_usadas", [])
            if tools:
                st.markdown(
                    f'<p style="color:#6b7280; font-size:0.875rem; margin-top:1rem;">'
                    f'{icon("build")} Tools: {", ".join(tools)}</p>',
                    unsafe_allow_html=True,
                )
            if resultado.get("requiere_aprobacion"):
                st.markdown(
                    f'<p style="color:#6b7280; font-size:0.875rem; margin-top:0.5rem;">'
                    f'{icon("warning")} Esta acción requiere aprobación humana</p>',
                    unsafe_allow_html=True,
                )

        # Añadir a historial
        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": respuesta,
                "agente": agente_activo,
            }
        )
