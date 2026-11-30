"""
Componente de la barra lateral (sidebar) para CAVA Agente Comercial.
Contiene navegación y estadísticas rápidas del CRM.
"""

import re
import streamlit as st
from src.rag.database import CAVADatabase
from streamlit_app.utils.icons import icon


def render_sidebar(db: CAVADatabase) -> str:
    """
    Renderizar barra lateral con navegación y stats rápidos.

    Args:
        db: Instancia de base de datos CAVADatabase

    Returns:
        str: Clave de la página activa ("Chat", "Dashboard", "Metricas", "CRM")
    """
    # Título del sidebar con ícono
    st.sidebar.markdown(f"""
    <div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:1.25rem;">
        {icon("building")}
        <div style="font-size:1.125rem; font-weight:700; color:var(--c-ink);">CAVA Agente Comercial</div>
    </div>
    """, unsafe_allow_html=True)

    # Navegación con radio (Streamlit renderiza :material/nombre: correctamente en radio)
    st.sidebar.markdown("**Navegación**")

    pagina = st.sidebar.radio(
        "",
        [
            f"{icon('message')} Chat con Agente",
            f"{icon('dashboard')} Dashboard Pipeline",
            f"{icon('activity')} Métricas Agentes",
            f"{icon('database')} Explorar CRM",
        ],
        label_visibility="collapsed",
        index=["Chat", "Dashboard", "Metricas", "CRM"].index(
            st.session_state.get("pagina_activa", "Chat")
        ),
    )

    # Limpiar prefijo :material/nombre: del string devuelto por radio
    pagina_limpia = re.sub(r":material/\w+:\s*", "", pagina)

    # Mapear selección a clave
    mapa_pagina = {
        "Chat con Agente": "Chat",
        "Dashboard Pipeline": "Dashboard",
        "Métricas Agentes": "Metricas",
        "Explorar CRM": "CRM",
    }
    st.session_state["pagina_activa"] = mapa_pagina[pagina_limpia]

    st.sidebar.divider()

    # Stats rápidas
    st.sidebar.markdown("### Resumen Rápido")
    col1, col2 = st.sidebar.columns(2)
    with col1:
        st.metric(label="Empresas", value=db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0])
        st.metric(label="Oportunidades", value=db.conn.execute("SELECT COUNT(*) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')").fetchone()[0])
    with col2:
        st.metric(label="Contactos", value=db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0])
        valor_pipe = db.conn.execute("SELECT SUM(valor_estimado) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')").fetchone()[0]
        st.metric(label="Valor Pipeline", value=f"${valor_pipe:,.0f}" if valor_pipe else "$0")

    st.sidebar.divider()
    st.sidebar.caption("v0.1.0 — EP1/EP2/EP3 Integrated")

    return st.session_state.get("pagina_activa", "Chat")