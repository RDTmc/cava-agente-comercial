"""Sidebar estilo Linear.app — branding y stats bajo la navegacion nativa.

REGLA EMPÍRICA (verificada con Playwright): cada st.sidebar.markdown debe
contener UN SOLO <div> raíz. Varios <div> hermanos hacen que el wrapper de
Streamlit mida solo el primero y el resto se superponga con el bloque siguiente.
"""

import streamlit as st
from src.rag.database import CAVADatabase


def render_sidebar_stats(db: CAVADatabase) -> None:
    """Branding + resumen de metricas debajo de la navegacion nativa.

    TODO va DESPUES de pg.run(): st.navigation se inyecta al tope del sidebar.
    """
    st.sidebar.markdown(
        '<div style="line-height:1.35;">'
        '<span style="font-size:0.9375rem;font-weight:700;color:#e8eaf2;'
        'letter-spacing:-0.02em;">CAVA</span><br>'
        '<span style="font-size:0.625rem;font-weight:500;color:#8b90a0;'
        'letter-spacing:0.1em;text-transform:uppercase;">Agente Comercial</span>'
        '</div>',
        unsafe_allow_html=True,
    )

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

    # Resumen + stats en UN solo div, lineas separadas con <br>
    st.sidebar.markdown(
        '<div style="line-height:1.7;">'
        '<span style="font-size:0.625rem;font-weight:600;color:#8b90a0;'
        'letter-spacing:0.08em;text-transform:uppercase;">Resumen</span><br>'
        f'<span style="font-size:0.6875rem;color:#9ca3af;"><b style="color:#e8eaf2;">{empresas}</b> Empresas'
        f' &nbsp;·&nbsp; <b style="color:#e8eaf2;">{opps}</b> Oportunidades</span><br>'
        f'<span style="font-size:0.6875rem;color:#9ca3af;"><b style="color:#e8eaf2;">{contactos}</b> Contactos'
        f' &nbsp;·&nbsp; <b style="color:#e8eaf2;">{pipeline}</b> Pipeline</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.caption("v0.2")
