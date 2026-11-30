"""
Sidebar estilo Linear.app
Lista vertical minimalista con iconos Material Symbols.
Espaciado compacto entre items, hover sutil, pill activo.
"""

import streamlit as st
from src.rag.database import CAVADatabase


# ============================================================
# CSS global sidebar — Linear style tokens
# ============================================================
def _inject_css():
    """CSS que transforma los botones del sidebar en lista estilo Linear."""
    st.sidebar.markdown(
        """
        <style>
        /* ===== Botones de navegacion compactos ===== */

        [data-testid="stSidebar"] .stButton > button {
            width: 100% !important;
            background-color: transparent !important;
            border: none !important;
            color: #9ca3af !important;
            font-size: 0.8125rem !important;
            font-weight: 400 !important;
            padding: 4px 12px !important;
            margin: 0 0 0.5px 0 !important;           /* ultra compacto */
            text-align: left !important;
            border-radius: 6px !important;
            min-height: auto !important;
            letter-spacing: 0 !important;
            transition: all 0.15s ease !important;
            white-space: nowrap !important;
        }

        /* Hover: fondo ligeramente mas claro, texto blanco */
        [data-testid="stSidebar"] .stButton > button:hover {
            background-color: rgba(255, 255, 255, 0.05) !important;
            color: #ffffff !important;
        }

        /* Activo: pill highlight suave + negrita */
        [data-testid="stSidebar"] .stButton > button[aria-pressed="true"] {
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #ffffff !important;
            font-weight: 600 !important;
        }

        /* Eliminar outline de foco */
        [data-testid="stSidebar"] .stButton > button:focus-visible {
            box-shadow: none !important;
            outline: none !important;
        }

        /* Separadores sutiles */
        [data-testid="stSidebar"] hr {
            border-top: 1px solid rgba(255, 255, 255, 0.04) !important;
            margin: 10px 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# Navegacion con iconos representativos (Material Symbols nativos)
_NAV = [
    {"label": ":material/chat: Chat",      "key": "Chat"},
    {"label": ":material/dashboard: Dashboard", "key": "Dashboard"},
    {"label": ":material/insights: Metrics", "key": "Metricas"},
    {"label": ":material/database: CRM",   "key": "CRM"},
]


def render_sidebar(db: CAVADatabase) -> str:
    """
    Renderizar sidebar con navegacion estilo Linear.app.

    Args:
        db: Instancia de base de datos CAVADatabase

    Returns:
        Clave de la pagina activa
    """
    _inject_css()
    pagina_actual = st.session_state.get("pagina_activa", "Chat")

    # ── Logo / Titulo ──────────────────────────────────────
    st.sidebar.markdown(
        '<div style="font-size:0.9375rem;font-weight:700;color:#fff;'
        'letter-spacing:-0.02em;line-height:1.2;margin-bottom:2px;">'
        "CAVA</div>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div style="font-size:0.625rem;font-weight:500;color:#4b5060;'
        'letter-spacing:0.1em;text-transform:uppercase;margin:0 0 10px 0;">'
        "Agente Comercial</div>",
        unsafe_allow_html=True,
    )

    # Navegacion con iconos + espaciado compacto
    for item in _NAV:
        activado = pagina_actual == item["key"]
        btn_type = "primary" if activado else "secondary"
        if st.sidebar.button(item["label"], key=f"_nav_{item['key']}", type=btn_type):
            st.session_state["pagina_activa"] = item["key"]
            st.rerun()

    # Separador
    st.sidebar.divider()

    # Stats rapidas
    st.sidebar.markdown(
        '<p style="font-size:0.625rem;font-weight:600;color:#4b5060;'
        'letter-spacing:0.08em;text-transform:uppercase;margin:0 0 8px 0;">'
        "Resumen</p>",
        unsafe_allow_html=True,
    )

    col1, col2 = st.sidebar.columns(2)
    with col1:
        _safe_metric("Empresas", lambda: db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0])
        _safe_metric("Opps.", lambda: db.conn.execute(
            "SELECT COUNT(*) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
        ).fetchone()[0])
    with col2:
        _safe_metric("Contactos", lambda: db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0])
        _safe_metric("Pipeline", lambda: _valor_pipeline(db))

    st.sidebar.caption('v0.2')

    return st.session_state.get("pagina_activa", "Chat")


def _safe_metric(label, get_value):
    try:
        value = get_value()
        st.metric(label=label, value=value)
    except Exception:
        st.metric(label=label, value="—")


def _valor_pipeline(db: CAVADatabase) -> str:
    row = db.conn.execute(
        "SELECT SUM(valor_estimado) FROM oportunidades "
        "WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
    ).fetchone()
    val = row[0] if row and row[0] else 0
    return f"${val:,.0f}"
