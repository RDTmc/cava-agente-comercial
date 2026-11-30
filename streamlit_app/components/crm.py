"""
Componente de explorador de CRM.
Permite navegar por empresas, contactos, oportunidades y documentos de conocimiento.
"""

import streamlit as st
from src.rag.database import CAVADatabase


def render_explorar_crm(db: CAVADatabase):
    """
    Renderizar explorador de CRM.

    Args:
        db: Instancia de base de datos CAVADatabase
    """
    st.markdown(
        '<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        "Explorar CRM</div>",
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Empresas", "Contactos", "Oportunidades", "Documentos Conocimiento"]
    )

    with tab1:
        try:
            empresas = db.buscar_empresas(limite=50)
        except Exception as e:
            st.error(f"Error cargando empresas: {e}")
            empresas = []
        # Excluir empresas de prueba (contaminan la vista real)
        empresas = [
            emp for emp in empresas
            if not any(p in str(emp.get("nombre", "")).lower()
                       for p in ("test", "pytest", "demo", "dummy", "fixture"))
        ]
        for emp in empresas:
            with st.expander(
                f"{emp.get('nombre', 'N/A')} ({emp.get('industria', 'N/A')}, {emp.get('tamaño', 'N/A')}) - Score: {emp.get('score_calidad', 'N/A')}"
            ):
                st.json(emp)

    with tab2:
        try:
            rows = db.conn.execute(
                "SELECT * FROM contactos ORDER BY fecha_creacion DESC LIMIT 50"
            ).fetchall()
            cols = [desc[0] for desc in db.conn.description]
            for c in rows:
                st.json(dict(zip(cols, c)))
        except Exception as e:
            st.error(f"Error cargando contactos: {e}")

    with tab3:
        try:
            pipeline = db.obtener_pipeline()
        except Exception as e:
            st.error(f"Error cargando oportunidades: {e}")
            pipeline = []
        for opp in pipeline:
            with st.expander(
                f"#{opp.get('oportunidad_id', 'N/A')} {opp.get('empresa_nombre', 'N/A')} - {opp.get('etapa', 'N/A')}"
            ):
                st.json(opp)

    with tab4:
        try:
            rows = db.conn.execute(
                "SELECT id, titulo, categoria, fecha_creacion FROM documentos_conocimiento ORDER BY fecha_creacion DESC LIMIT 20"
            ).fetchall()
            cols = [desc[0] for desc in db.conn.description]
            for d in rows:
                st.json(dict(zip(cols, d)))
        except Exception as e:
            st.error(f"Error cargando documentos: {e}")
