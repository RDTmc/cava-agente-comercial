"""
Componente de chat con el agente CAVA.
Interfaz limpia, sin emojis, solo Material Symbols en contextos nativos de Streamlit.
Boton de reinicio pequeno, posicionado a la derecha del selector.
"""

import streamlit as st
from src.agent.core import CAVAAgent


# ============================================================
# Badges del agente (sin icons, solo texto + CSS)
# ============================================================
def _agent_badge(agente_nombre: str):
    """Badge del agente con colores unicos por rol."""
    color_map = {
        "orquestador": "#84cc16",
        "investigador": "#60a5fa",
        "director_comercial": "#f59e0b",
        "redactor": "#c084fc",
    }
    color = color_map.get(agente_nombre, "#a5a9b8")
    st.markdown(
        f'<span style="display:inline-flex; align-items:center; padding:0.2rem 0.6rem; '
        f'border-radius:999px; font-size:0.6rem; font-weight:700; margin-bottom:0.4rem; '
        f'text-transform:uppercase; letter-spacing:0.06em; background-color:#121826; '
        f'color:{color}; border:1px solid {color}; opacity:0.8;">{agente_nombre}</span>',
        unsafe_allow_html=True,
    )


# ============================================================
# Helpers puros
# ============================================================
def _build_lead_options(pipeline):
    """Opciones de contexto desde el pipeline."""
    opciones = ["Ninguna — contexto general"] + [
        f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
        for o in pipeline
    ]
    return opciones


def _extract_oportunidad_id(seleccion):
    """Extraer ID de la seleccion del selectbox."""
    if seleccion == "Ninguna — contexto general":
        return None
    try:
        return int(seleccion.split()[0].replace("#", ""))
    except Exception:
        return None


# ============================================================
# Renderizado de respuestas del agente
# ============================================================
def _render_respuesta(resultado):
    """Mostrar respuesta con badge y metadata profesional."""
    agente_activo = resultado.get("agente_activo", "orquestador")
    respuesta = resultado["respuesta"]

    # Badge del agente activo
    _agent_badge(agente_activo)
    st.markdown(respuesta)

    # Metadata de procesamiento (solo si hay herramientas)
    tools = resultado.get("tools_usadas", [])
    if tools:
        st.markdown(
            '<div style="margin-top:0.5rem;padding-top:0.4rem;border-top:1px solid #1e293b;">'
            '<span style="font-size:0.55rem;font-weight:600;color:#3a4558;'
            'text-transform:uppercase;letter-spacing:0.08em;">Procesamiento</span>'
            f'<br><span style="font-size:0.65rem;color:#6b7280;">{", ".join(tools)}</span>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Indicador de aprobacion humana
    if resultado.get("requiere_aprobacion"):
        st.info("Esta accion requiere tu validacion antes de ejecutarse.")


def _procesar_mensaje(agente, prompt, oportunidad_id):
    """Procesar mensaje con el agente, manejo de errores."""
    try:
        resultado = agente.procesar_mensaje(
            mensaje=prompt,
            oportunidad_id=oportunidad_id,
        )
    except Exception as e:
        resultado = {
            "respuesta": f"Error al procesar: {e}",
            "agente_activo": "orquestador",
            "tools_usadas": [],
            "requiere_aprobacion": False,
        }
    return resultado


# ============================================================
# Componentes de UI del chat
# ============================================================
def _render_encabezado():
    """Encabezado con headline comercial fuerte y tagline de valor."""
    # Linea decorativa verde a la izquierda del titulo
    st.markdown(
        '<div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.5rem;">'
        '<div style="height:1.8rem;width:3px;background:#84cc16;border-radius:2px;"></div>'
        '<div style="font-size:1.7rem;font-weight:800;letter-spacing:-0.03em;color:#e8eaf2;line-height:1.1;">'
        "Chat Comercial CAVA"
        '</div></div>',
        unsafe_allow_html=True,
    )

    # Headline comercial (urgencia + problema real)
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:500;color:#a5a9b8;margin:0 0 0.25rem 0;'
        'padding-left:0.6rem;"'
        'style="font-size:0.9rem;font-weight:500;color:#a5a9b8;margin:0 0 0.25rem 0;">'
        'Cada lead sin respuesta inmediata hoy es una venta para tu competencia.'
        '</p>',
        unsafe_allow_html=True,
    )

    # Sub-linea descriptiva breve
    st.markdown(
        '<p style="font-size:0.75rem;color:#3a4558;margin:0 0 0.15rem 0;padding-left:0.6rem;">'
        'Investigación automatica • Propuestas precisas • Pipeline bajo control'
        '</p>',
        unsafe_allow_html=True,
    )

    # Tagline de capacidades
    st.markdown(
        '<p style="font-size:0.65rem;color:#2a3446;margin:0 0 1.5rem 0;padding-left:0.6rem;">'
        'Inglés, francés, portugués. Marca, packaging, branding — todo integrado.'
        '</p>',
        unsafe_allow_html=True,
    )


def _render_contexto(agente):
    """Selector de oportunidad + boton reinicio pequeno."""
    try:
        pipeline = agente.db.obtener_pipeline()
    except Exception:
        pipeline = []

    opciones = _build_lead_options(pipeline)
    seleccion = st.selectbox(
        "",
        opciones,
        placeholder="Seleccionar oportunidad para contexto...",
        label_visibility="collapsed",
        key="lead_context",
    )

    # Boton de reinicio: pequeno, icono solo, con tooltip
    if st.button(":material/refresh:", key="btn_reiniciar", help="Reiniciar conversacion"):
        st.session_state.chat_history = []
        st.rerun()

    return _extract_oportunidad_id(seleccion)


def _render_historial():
    """Mostrar mensajes del historial."""
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                _agent_badge(msg.get("agente", "orquestador"))
            st.markdown(msg["content"])


# ============================================================
# Orquestador principal
# ============================================================
def render_chat(agente: CAVAAgent):
    """Interfaz completa de chat comercial."""
    _render_encabezado()

    # Historial inicial
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Contexto + reinicio
    oportunidad_id = _render_contexto(agente)

    # Historial de mensajes
    _render_historial()

    # Input de usuario
    if prompt := st.chat_input("Escribe tu consulta..."):
        # Mensaje del usuario
        st.session_state.chat_history.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        # Respuesta del agente
        with st.chat_message("assistant"):
            with st.spinner():
                resultado = _procesar_mensaje(agente, prompt, oportunidad_id)
            _render_respuesta(resultado)

        # Guardar en historial
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": resultado["respuesta"],
            "agente": resultado.get("agente_activo", "orquestador"),
        })
