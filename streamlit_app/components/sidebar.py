"""
Componente de la barra lateral (sidebar) para CAVA Agente Comercial.
Navegacion tipo lista vertical minimalista (sin checkboxes visibles).
Cada item reacciona al hover: fundo sutil + cambio de color.
Activo se marca con borde izquierdo verde + negrita + color verde.
"""

import streamlit as st
from src.rag.database import CAVADatabase


# ============================================================
# Inyectar CSS para botones de navegacion estilo lista limpia
# ============================================================
def _inject_sidebar_css():
    """CSS que convierte los botones de navegacion en lista minimalista tipo VSCode."""
    st.sidebar.markdown(
        """
        <style>
        /* Boton secundario = texto plano hasta hover */
        [data-testid="stSidebar"] .stButton > button[type="secondary"] {
            background-color: transparent !important;
            border: none !important;
            color: #6b7280 !important;
            font-size: 0.8125rem !important;
            font-weight: 500 !important;
            padding: 0.35rem 0.6rem !important;
            text-align: left !important;
            border-radius: 4px !important;
            min-height: 32px !important;
            letter-spacing: 0.01em !important;
        }

        /* Hover => fondo sutil + texto blanco */
        [data-testid="stSidebar"] .stButton > button[type="secondary"]:hover {
            background-color: #1a2233 !important;
            color: #e8eaf2 !important;
        }

        /* Activo => borde izquierdo verde + negrita + texto verde */
        [data-testid="stSidebar"] .stButton > button[type="primary"] {
            background-color: transparent !important;
            border: none !important;
            border-left: 2.5px solid #84cc16 !important;
            color: #84cc16 !important !important;
            font-weight: 700 !important;
            font-size: 0.8125rem !important;
            padding: 0.35rem 0.6rem !important;
            text-align: left !important;
            border-radius: 0 4px 4px 0 !important;
            min-height: 32px !important;
            letter-spacing: 0.01em !important;
        }

        /* Eliminar el contorno de foco del boton primario */
        [data-testid="stSidebar"] .stButton > button[type="primary"]:focus-visible,
        [data-testid="stSidebar"] .stButton > button[type="secondary"]:focus-visible {
            box-shadow: none !important;
            outline: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# Datos de navegacion
# ============================================================
_NAV = [
    {"label": "Chat",         "key": "Chat"},
    {"label": "Dashboard",    "key": "Dashboard"},
    {"label": "Métricas",     "key": "Metricas"},
    {"label": "CRM",          "key": "CRM"},
]


def render_sidebar(db: CAVADatabase) -> str:
    """
    Renderizar sidebar con navegacion tipo lista vertical limpia.

    Args:
        db: Instancia de base de datos CAVADatabase

    Returns:
        str: Clave de la pagina activa
    """
    _inject_sidebar_css()

    pagina_actual = st.session_state.get("pagina_activa", "Chat")

    # ── Titulo CAVA ────────────────────────────────────────
    st.sidebar.markdown(
        '<div style="font-size:1.25rem;font-weight:800;color:#e8eaf2;'
        'letter-spacing:-0.02em;line-height:1.15;margin-bottom:0.15rem;">'
        "CAVA</div>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div style="font-size:0.65rem;font-weight:600;color:#84cc16;'
        'letter-spacing:0.14em;text-transform:uppercase;margin:0 0 1.5rem 0;">'
        "Agente Comercial</div>",
        unsafe_allow_html=True,
    )

    # Separador fino
    st.sidebar.markdown(
        '<hr style="border:none;border-top:1px solid #1e293b;margin:0 0 1rem 0;">',
        unsafe_allow_html=True,
    )

    # ── Navegacion — botones limpios tipo lista ────────────
    for item in _NAV:
        activado = pagina_actual == item["key"]
        btn_type = "primary" if activado else "secondary"

        if st.sidebar.button(item["label"], key=f"_nav_{item['key']}", type=btn_type):
            st.session_state["pagina_activa"] = item["key"]
            st.rerun()

    # ── Stats rapidas ──────────────────────────────────────
    st.sidebar.divider()

    st.sidebar.markdown(
        '<p style="font-size:0.55rem;font-weight:600;color:#3a4558;'
        'text-transform:uppercase;letter-spacing:0.12em;margin:0 0 0.5rem 0;">'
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


# ============================================================
# Helpers metricas seguras
# ============================================================
def _safe_metric(label, get_value):
    """Renderizar métrica de forma segura."""
    try:
        value = get_value()
        st.metric(label=label, value=value)
    except Exception:
        st.metric(label=label, value="—")


def _valor_pipeline(db: CAVADatabase) -> str:
    """Valor total del pipeline activo."""
    row = db.conn.execute(
        "SELECT SUM(valor_estimado) FROM oportunidades "
        "WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
    ).fetchone()
    val = row[0] if row and row[0] else 0
    return f"${val:,.0f}"
