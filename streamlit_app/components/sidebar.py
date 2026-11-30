"""
Componente de la barra lateral (sidebar) para CAVA Agente Comercial.
Contiene navegación visual tipo tiles y estadísticas rápidas del CRM.
"""

import streamlit as st
from src.rag.database import CAVADatabase


# ============================================================
# Inyectar CSS global para sidebar moderno (tiles + hover)
# ============================================================
def _inject_sidebar_css():
    """CSS personalizado que transforma el radio de navegación en tiles interactivos."""
    st.sidebar.markdown(
        """
        <style>
        /* ===== Navegación estilo tiles ===== */

        /* Layout horizontal de los radios */
        [data-testid="stSidebar"] > div div[role="radiogroup"] {
            display: grid !important;
            grid-template-columns: repeat(4, 1fr) !important;
            gap: 6px !important;
            margin-bottom: 1.5rem !important;
        }

        /* Cada opción individual */
        [data-testid="stSidebar"] > div div[role="radiogroup"] label {
            display: flex !important;
            flex-direction: column !important;
            align-items: center !important;
            justify-content: center !important;
            padding: 14px 4px 10px !important;
            border-radius: 10px !important;
            background-color: #121826 !important;
            border: 1px solid #2a3446 !important;
            cursor: pointer !important;
            transition: all 0.2s ease !important;
            min-height: 72px !important;
        }

        /* Hover */
        [data-testid="stSidebar"] > div div[role="radiogroup"] label:hover {
            background-color: #1a2233 !important;
            border-color: #3a4558 !important;
            box-shadow: 0 2px 8px rgba(132, 204, 22, 0.1);
            transform: translateY(-1px);
        }

        /* Estado activo (checked) */
        [data-testid="stSidebar"] > div div[role="radiogroup"]
            label[data-checked="true"] {
            background-color: #0f1a0a !important;
            border-color: #84cc16 !important;
            color: #84cc16 !important;
            box-shadow: 0 0 0 1px #84cc16, 0 2px 8px rgba(132, 204, 22, 0.15) !important;
        }

        /* Icono Material dentro de cada tile */
        [data-testid="stSidebar"] > div div[role="radiogroup"] label span {
            font-size: 1.4rem !important;
            margin-bottom: 3px !important;
        }

        /* Texto del label */
        [data-testid="stSidebar"] > div div[role="radiogroup"] label p,
        [data-testid="stSidebar"] > div div[role="radiogroup"] label span[aria-hidden] {
            font-size: 0.65rem !important;
            font-weight: 600 !important;
            color: #a5a9b8 !important;
            letter-spacing: 0.04em !important;
            text-transform: uppercase !important;
            margin-top: 2px !important;
        }

        [data-testid="stSidebar"] > div div[role="radiogroup"]
            label[data-checked="true"] p,
        [data-testid="stSidebar"] > div div[role="radiogroup"]
            label[data-checked="true"] span[aria-hidden] {
            color: #84cc16 !important;
        }

        /* Ocultar los inputs radio nativos */
        [data-testid="stSidebar"] > div div[role="radiogroup"] input[type="radio"] {
            display: none !important;
        }

        /* Eliminar borde/focus del radiogroup */
        [data-testid="stSidebar"] > div div[role="radiogroup"] {
            outline: none !important;
            box-shadow: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# Datos de navegación
# ============================================================
_NAV_ITEMS = [
    {"label": "Chat",        "icon": ":material/chat:",       "key": "Chat"},
    {"label": "Dashboard",   "icon": ":material/dashboard:",  "key": "Dashboard"},
    {"label": "Métricas",    "icon": ":material/insights:",   "key": "Metricas"},
    {"label": "CRM",         "icon": ":material/database:",   "key": "CRM"},
]


def render_sidebar(db: CAVADatabase) -> str:
    """
    Renderizar barra lateral con navegación tipo tiles y stats rápidos.

    Args:
        db: Instancia de base de datos CAVADatabase

    Returns:
        str: Clave de la página activa ("Chat", "Dashboard", "Metricas", "CRM")
    """
    _inject_sidebar_css()

    pagina_actual = st.session_state.get("pagina_activa", "Chat")

    # ── Título CAVA ────────────────────────────────────────
    st.sidebar.markdown(
        '<div style="'
        'font-size:1.35rem;font-weight:800;'
        'color:#e8eaf2;letter-spacing:-0.02em;'
        'line-height:1.15;margin-bottom:0.25rem;text-align:center;">'
        "CAVA</div>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div style="'
        'font-size:0.75rem;font-weight:600;'
        'color:#84cc16;letter-spacing:0.12em;'
        'text-transform:uppercase;margin:0 0 1.5rem 0;text-align:center;">'
        "Agente Comercial</div>",
        unsafe_allow_html=True,
    )

    # Separador sutil
    st.sidebar.markdown(
        '<hr style="border:none;border-top:1px solid #1e293b;margin:0 0 1.25rem 0;">',
        unsafe_allow_html=True,
    )

    # ── Navegación tiles (radio invisible) ─────────────────
    # Construir lista con icono + espacio + label
    opciones = []
    indice_inicial = 0

    for idx, item in enumerate(_NAV_ITEMS):
        if item["key"] == pagina_actual:
            indice_inicial = idx
        opciones.append(f'{item["icon"]} {item["label"]}')

    seleccionada = st.sidebar.radio(
        "",
        opciones,
        label_visibility="visible",
        index=indice_inicial,
        key="nav_tiles",
    )

    # Mapear selección → clave interna
    mapa = {item["label"]: item["key"] for item in _NAV_ITEMS}
    st.session_state["pagina_activa"] = mapa.get(seleccionada.split(" ", 1)[-1], "Chat")

    # ── Stats rápidas ──────────────────────────────────────
    st.sidebar.divider()

    st.sidebar.markdown(
        '<p style="font-size:0.6rem;font-weight:600;color:#6b7280;'
        'text-transform:uppercase;letter-spacing:0.1em;margin:0 0 0.75rem 0;">'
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

    st.sidebar.divider()
    st.sidebar.caption('v0.2')

    return st.session_state.get("pagina_activa", "Chat")


# ============================================================
# Helpers de métricas seguras
# ============================================================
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
