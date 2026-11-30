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
from src.rag.database import init_db, get_db
from src.rag.embeddings import get_embeddings

# Importar componentes
from streamlit_app.components.sidebar import render_sidebar
from streamlit_app.components.chat import render_chat
from streamlit_app.components.dashboard import render_dashboard_pipeline
from streamlit_app.components.metrics import render_metricas_agentes
from streamlit_app.components.crm import render_explorar_crm

st.set_page_config(
    page_title="CAVA Agente Comercial",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inyectar CSS del tema Vantage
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
    """Inicializar BD, embeddings y agente (cacheado)."""
    db = init_db("data/cava.duckdb")
    embeddings = get_embeddings()
    agente = CAVAAgent(db)
    return db, embeddings, agente


def main():
    """Función principal de la app Streamlit."""
    # Inicializar página activa si no existe
    if "pagina_activa" not in st.session_state:
        st.session_state["pagina_activa"] = "Chat"

    # Inicializar sistema
    db, embeddings, agente = inicializar_sistema()

    # Sidebar - obtener página activa
    pagina = render_sidebar(db)

    # Renderizar página seleccionada
    if pagina == "Chat":
        render_chat(agente)
    elif pagina == "Dashboard":
        render_dashboard_pipeline(db)
    elif pagina == "Metricas":
        render_metricas_agentes(agente)
    elif pagina == "CRM":
        render_explorar_crm(db)


if __name__ == "__main__":
    main()