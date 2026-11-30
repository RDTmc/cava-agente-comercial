"""
Componente de explorador de CRM.
Permite navegar por empresas, contactos, oportunidades y documentos de conocimiento.
"""

import streamlit as st
from src.rag.database import CAVADatabase
from streamlit_app.utils.icons import icon


def render_explorar_crm(db: CAVADatabase):
    """
    Renderizar explorador de CRM.

    Args:
        db: Instancia de base de datos CAVADatabase
    """
    st.markdown(f'<div class="main-header">{icon("database")} Explorar CRM</div>', unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs(["Empresas", "Contactos", "Oportunidades", "Documentos Conocimiento"])

    with tab1:
        empresas = db.buscar_empresas(limite=50)
        for emp in empresas:
            with st.expander(f"{emp['nombre']} ({emp['industria']}, {emp['tamaño']}) - Score: {emp['score_calidad']}"):
                st.json(emp)

    with tab2:
        contactos = db.conn.execute("SELECT * FROM contactos ORDER BY fecha_creacion DESC LIMIT 50").fetchall()
        for c in contactos:
            cols = [desc[0] for desc in db.conn.description]
            st.json(dict(zip(cols, c)))

    with tab3:
        pipeline = db.obtener_pipeline()
        for opp in pipeline:
            with st.expander(f"#{opp['oportunidad_id']} {opp['empresa_nombre']} - {opp['etapa']}"):
                st.json(opp)

    with tab4:
        docs = db.conn.execute("SELECT id, titulo, categoria, fecha_creacion FROM documentos_conocimiento ORDER BY fecha_creacion DESC LIMIT 20").fetchall()
        for d in docs:
            cols = [desc[0] for desc in db.conn.description]
            st.json(dict(zip(cols, d)))