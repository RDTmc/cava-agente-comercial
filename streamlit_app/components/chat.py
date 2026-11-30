"""
Componente de chat con el agente CAVA.
Permite interactuar con el orquestador, investigador, director comercial y redactor.
"""

import streamlit as st
from src.agent.core import CAVAAgent
from streamlit_app.utils.icons import icon


def render_chat(agente: CAVAAgent):
    """
    Renderizar interfaz de chat con el agente.

    Args:
        agente: Instancia de CAVAAgent
    """
    st.markdown(f'<div class="main-header">{icon("message")} Chat con Agente Comercial</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Asistente comercial impulsado por IA — Investigación, pipeline y propuestas</div>', unsafe_allow_html=True)

    # Inicializar historial en session_state
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Selector de lead/oportunidad para contexto
    col1, col2 = st.columns([3, 1])
    with col1:
        lead_options = ["Nuevo lead (sin contexto)"] + [
            f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
            for o in agente.db.obtener_pipeline()
        ]
        lead_seleccionado = st.selectbox("Contexto de oportunidad:", lead_options, key="lead_context")
    with col2:
        if st.button(f"{icon('refresh')} Reiniciar conversación", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()

    # Extraer IDs si hay selección
    lead_id = None
    oportunidad_id = None
    if lead_seleccionado != "Nuevo lead (sin contexto)":
        try:
            oportunidad_id = int(lead_seleccionado.split()[0].replace("#", ""))
        except:
            pass

    # Mostrar historial
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                if msg["role"] == "assistant":
                    agente_nombre = msg.get('agente', 'orquestador')
                    badge_class = f"badge-{agente_nombre}"
                    icono_map = {
                        "orquestador": "cpu",
                        "investigador": "search",
                        "director_comercial": "work",
                        "redactor": "edit",
                    }
                    icono_html = icon(icono_map.get(agente_nombre, "circle"))
                    st.markdown(f'<span class="agent-badge {badge_class}">{icono_html} {agente_nombre.upper()}</span>', unsafe_allow_html=True)
                st.markdown(msg["content"])

    # Input de chat
    if prompt := st.chat_input("Escribe tu mensaje... (ej: 'Investiga la empresa TechFood Chile', 'Genera propuesta para opp #3', '¿Cómo va el pipeline?')"):
        # Añadir mensaje usuario
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Procesar con agente
        with st.chat_message("assistant"):
            with st.spinner("Procesando..."):
                resultado = agente.procesar_mensaje(
                    mensaje=prompt,
                    lead_id=lead_id,
                    oportunidad_id=oportunidad_id
                )

            respuesta = resultado["respuesta"]
            agente_activo = resultado.get("agente_activo", "orquestador")

            badge_class = f"badge-{agente_activo}"
            icono_map = {
                "orquestador": "cpu",
                "investigador": "search",
                "director_comercial": "work",
                "redactor": "edit",
            }
            icono_html = icon(icono_map.get(agente_activo, "circle"))
            st.markdown(f'<span class="agent-badge {badge_class}">{icono_html} {agente_activo.upper()}</span>', unsafe_allow_html=True)
            st.markdown(respuesta)

            # Mostrar metadata si hay tools usadas
            tools = resultado.get("tools_usadas", [])
            if tools:
                st.markdown(f'<p class="text-muted mt-3">{icon("build")} Tools: {", ".join(tools)}</p>', unsafe_allow_html=True)
            if resultado.get("requiere_aprobacion"):
                st.markdown(f'<p class="text-muted mt-2">{icon("warning")} Esta acción requiere aprobación humana</p>', unsafe_allow_html=True)

        # Añadir a historial
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": respuesta,
            "agente": agente_activo
        })