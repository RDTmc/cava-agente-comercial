"""
Streamlit App: CAVA Agente Comercial - Chat + Dashboard.
Arquitectura modular: app.py es el orquestador, componentes en components/.
Diseño: Tema Vantage (Hallmark) con Material Symbols nativos de Streamlit.
"""

import streamlit as st
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))

# Cargar variables de entorno desde .env automáticamente
load_dotenv()

from src.agent.core import CAVAAgent
from src.rag.database import init_db
from src.rag.embeddings import get_embeddings

# Importar componentes
from streamlit_app.components.sidebar import render_sidebar_branding, render_sidebar_stats
from streamlit_app.components.chat import render_chat
from streamlit_app.components.dashboard import render_dashboard_pipeline
from streamlit_app.components.metrics import render_metricas_agentes
from streamlit_app.components.crm import render_explorar_crm

st.set_page_config(
    page_title="CAVA Agente Comercial",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_css():
    """Cargar archivo CSS del tema Vantage."""
    css_path = Path(__file__).parent / "styles" / "vantage.css"
    if css_path.exists():
        with open(css_path, "r", encoding="utf-8") as f:
            css = f.read()
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    else:
        st.warning("Archivo CSS no encontrado: styles/vantage.css")


_load_css()


@st.cache_resource
def inicializar_sistema():
    """Inicializar BD, embeddings y agente (cacheado por sesión)."""
    db = init_db("data/cava.duckdb")
    embeddings = get_embeddings()
    agente = CAVAAgent(db)  # test_mode=True por defecto (env CAVA_TEST_MODE)
    return db, embeddings, agente


def main():
    """Función principal de la app Streamlit."""
    # Inicializar sistema (cacheado)
    try:
        db, embeddings, agente = inicializar_sistema()
    except Exception as e:
        st.error(f"Error inicializando el sistema: {e}")
        st.stop()

    # Logo del sidebar (aparece arriba de la navegacion nativa)
    render_sidebar_branding(db)

    # Navegacion NATIVA de Streamlit (st.navigation + st.Page):
    # iconos Material, item activo resaltado, hover — sin CSS ni botones manuales
    paginas = [
        st.Page(lambda: render_chat(agente), title="Chat", icon=":material/chat:",
                url_path="chat", default=True),
        st.Page(lambda: render_dashboard_pipeline(db), title="Dashboard", icon=":material/dashboard:",
                url_path="dashboard"),
        st.Page(lambda: render_metricas_agentes(agente), title="Metrics", icon=":material/insights:",
                url_path="metrics"),
        st.Page(lambda: render_explorar_crm(db), title="CRM", icon=":material/database:",
                url_path="crm"),
    ]
    pg = st.navigation(paginas)

    # Renderizar página seleccionada con manejo de errores
    try:
        pg.run()
    except Exception as e:
        st.error(f"Error renderizando la página: {e}")

    # Stats debajo de la navegacion
    render_sidebar_stats(db)


if __name__ == "__main__":
    main()
