"""Sidebar estilo Linear.app — botones nativos (funcionan y navegan)."""

import streamlit as st
from src.rag.database import CAVADatabase


_NAV = [
    {"label": ":material/chat: Chat",          "key": "Chat"},
    {"label": ":material/dashboard: Dashboard", "key": "Dashboard"},
    {"label": ":material/insights: Metrics",    "key": "Metricas"},
    {"label": ":material/database: CRM",        "key": "CRM"},
]


def render_sidebar(db: CAVADatabase) -> str:
    """Renderizar sidebar con navegacion nativa compacta."""
    pagina_actual = st.session_state.get("pagina_activa", "Chat")

    # ── Logo ───────────────────────────────────────────────
    st.sidebar.markdown(
        '<div style="font-size:0.9375rem;font-weight:700;color:#fff;'
        'letter-spacing:-0.02em;line-height:1.2;">CAVA</div>'
        '<div style="font-size:0.625rem;font-weight:500;color:#4b5060;'
        'letter-spacing:0.1em;text-transform:uppercase;">Agente Comercial</div>',
        unsafe_allow_html=True,
    )

    # ── Navegacion (botones nativos — CSS comprime el gap) ─
    for item in _NAV:
        activado = pagina_actual == item["key"]
        btn_type = "primary" if activado else "secondary"
        if st.sidebar.button(item["label"], key=f"_nav_{item['key']}", type=btn_type,
                             use_container_width=True):
            st.session_state["pagina_activa"] = item["key"]
            st.rerun()

    # ── Stats ──────────────────────────────────────────────
    empresas = opps = contactos = pipeline = "—"
    try:
        empresas = db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0]
        opps = db.conn.execute(
            "SELECT COUNT(*) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
        ).fetchone()[0]
        contactos = db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0]
        row = db.conn.execute(
            "SELECT SUM(valor_estimado) FROM oportunidades "
            "WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
        ).fetchone()
        val = row[0] if row and row[0] else 0
        pipeline = f"${val:,.0f}"
    except Exception:
        pass

    st.sidebar.markdown(
        '<div style="margin-top:8px;font-size:0.625rem;font-weight:600;color:#4b5060;'
        'text-transform:uppercase;letter-spacing:0.08em;">Resumen</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        f'<div style="font-size:0.6875rem;color:#9ca3af;line-height:1.8;">'
        f'<b style="color:#e8eaf2;">{empresas}</b> Empresas &nbsp;·&nbsp; '
        f'<b style="color:#e8eaf2;">{opps}</b> Oportunidades<br>'
        f'<b style="color:#e8eaf2;">{contactos}</b> Contactos &nbsp;·&nbsp; '
        f'<b style="color:#e8eaf2;">{pipeline}</b> Pipeline</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.caption('v0.2')

    return st.session_state.get("pagina_activa", "Chat")
