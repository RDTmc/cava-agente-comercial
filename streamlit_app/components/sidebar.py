"""
Componente de la barra lateral (sidebar) para CAVA Agente Comercial.
Contiene navegación y estadísticas rápidas del CRM.
"""

import streamlit as st
from src.rag.database import CAVADatabase
from streamlit_app.utils.icons import icon


def _safe_metric(label, get_value):
    """Renderizar métrica de forma segura, manejando errores de BD."""
    try:
        value = get_value()
        st.metric(label=label, value=value)
    except Exception:
        st.metric(label=label, value="—")


def _valor_pipeline(db: CAVADatabase) -> str:
    """Obtener valor total del pipeline activo como string formateado."""
    row = db.conn.execute(
        "SELECT SUM(valor_estimado) FROM oportunidades "
        "WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
    ).fetchone()
    val = row[0] if row and row[0] else 0
    return f"${val:,.0f}"


def render_sidebar(db: CAVADatabase) -> str:
    """
    Renderizar barra lateral con navegación y stats rápidos.

    Args:
        db: Instancia de base de datos CAVADatabase

    Returns:
        str: Clave de la página activa ("Chat", "Dashboard", "Metricas", "CRM")
    """
    # Título del sidebar con ícono Material (funciona en markdown)
    st.sidebar.markdown(
        f'<div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:1.25rem;">'
        f'{icon("building")}'
        f'<div style="font-size:1.125rem; font-weight:700; color:#e8eaf2;">CAVA Agente Comercial</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Navegación con radio (texto plano, sin íconos embebidos que rompan el retorno de valor)
    st.sidebar.markdown("**Navegación**")

    pagina = st.sidebar.radio(
        "",
        [
            "Chat con Agente",
            "Dashboard Pipeline",
            "Métricas Agentes",
            "Explorar CRM",
        ],
        label_visibility="collapsed",
        key="sidebar_radio",
    )

    # Mapear selección a clave de página
    mapa_pagina = {
        "Chat con Agente": "Chat",
        "Dashboard Pipeline": "Dashboard",
        "Métricas Agentes": "Metricas",
        "Explorar CRM": "CRM",
    }
    st.session_state["pagina_activa"] = mapa_pagina[pagina]

    st.sidebar.divider()

    # Stats rápidas con manejo de errores
    st.sidebar.markdown("### Resumen Rápido")
    col1, col2 = st.sidebar.columns(2)
    with col1:
        _safe_metric(
            "Empresas",
            lambda: db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0],
        )
        _safe_metric(
            "Oportunidades",
            lambda: db.conn.execute(
                "SELECT COUNT(*) FROM oportunidades "
                "WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
            ).fetchone()[0],
        )
    with col2:
        _safe_metric(
            "Contactos",
            lambda: db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0],
        )
        _safe_metric("Valor Pipeline", lambda: _valor_pipeline(db))

    st.sidebar.divider()
    st.sidebar.caption("v0.1.0 — EP1/EP2/EP3 Integrated")

    return st.session_state.get("pagina_activa", "Chat")
