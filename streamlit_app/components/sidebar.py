"""
Sidebar estilo Linear.app
Lista vertical minimalista, hover sutil, estado activo pill-silhouette.
Sin checkboxes, sin bordes gruesos, sin contenedores visibles.
Tokens: bg-dark #0d0f14 · #131620 · texto-gris #9ca3af · activo #2a2e3a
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
        /* ===== Botones de navegacion ===== */

        [data-testid="stSidebar"] .stButton > button {
            width: 100% !important;
            background-color: transparent !important;
            border: none !important;
            color: #9ca3af !important;
            font-size: 0.8125rem !important;
            font-weight: 400 !important;
            padding: 8px 12px !important;
            margin: 1px 0 !important;
            text-align: left !important;
            border-radius: 8px !important;
            min-height: auto !important;
            letter-spacing: 0.01em !important;
            transition: all 0.15s ease !important;
        }

        /* Hover: fondo ligeramente mas claro, texto blanco */
        [data-testid="stSidebar"] .stButton > button:hover {
            background-color: rgba(255, 255, 255, 0.05) !important;
            color: #ffffff !important;
        }

        /* Activo: pill highlight suave + negrita + color blanco */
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
            margin: 12px 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


_NAV = [
    {"label": "Chat",         "key": "Chat"},
    {"label": "Dashboard",    "key": "Dashboard"},
    {"label": "Métricas",     "key": "Metricas"},
    {"label": "CRM",          "key": "CRM"},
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
        '<div style="display:flex;align-items:center;justify-content:space-between;'
        'margin:0 0 4px 0;">'
        '<span style="font-size:0.9375rem;font-weight:700;color:#fff;'
        'letter-spacing:-0.02em;line-height:1.2;">CAVA</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div style="font-size:0.625rem;font-weight:500;color:#4b5060;'
        'letter-spacing:0.1em;text-transform:uppercase;margin:0 0 12px 0;">'
        "Agente Comercial</div>",
        unsafe_allow_html=True,
    )

    # Navegacion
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
