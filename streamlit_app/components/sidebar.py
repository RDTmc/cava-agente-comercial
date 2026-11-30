"""Sidebar estilo Linear.app — logo y stats. La navegacion la maneja st.navigation."""

import streamlit as st
from src.rag.database import CAVADatabase


def render_sidebar_branding(db: CAVADatabase) -> None:
    """Logo CAVA + resumen de stats en el sidebar (sin navegacion manual)."""
    st.sidebar.markdown(
        '<div style="font-size:0.9375rem;font-weight:700;color:#e8eaf2;'
        'letter-spacing:-0.02em;line-height:1.2;">CAVA</div>'
        '<div style="font-size:0.625rem;font-weight:500;color:#8b90a0;'
        'letter-spacing:0.1em;text-transform:uppercase;">Agente Comercial</div>',
        unsafe_allow_html=True,
    )


def render_sidebar_stats(db: CAVADatabase) -> None:
    """Resumen de metricas debajo de la navegacion."""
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
        pass  # valores fallback ya definidos arriba

    st.sidebar.markdown(
        '<div style="font-size:0.625rem;font-weight:600;color:#8b90a0;'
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
    st.sidebar.caption("v0.2")
