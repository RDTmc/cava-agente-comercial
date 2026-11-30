"""
Streamlit App: CAVA Agente Comercial - Chat + Dashboard.
Diseño: Tema Vantage (Hallmark) adaptado para Streamlit.
Sin emojis. Íconos SVG inline (no dependen de JS). Colores hexadecimales.
Tipografía del sistema con pila Geologica fallback.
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

st.set_page_config(
    page_title="CAVA Agente Comercial",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- CSS Robusto para Streamlit ---
# Colores hexadecimales (más compatibles que OKLCH en todos los navegadores).
st.markdown("""
<style>
/* ===== Tokens de diseño Vantage (hexadecimal) ===== */
:root {
  --c-paper: #0b0e16;
  --c-paper-2: #121826;
  --c-paper-3: #1a2233;
  --c-ink: #e8eaf2;
  --c-ink-2: #a5a9b8;
  --c-muted: #6b7280;
  --c-rule: #2a3446;
  --c-rule-2: #3a4558;
  --c-accent: #84cc16;
  --c-accent-hi: #a3e635;
  --c-accent-ink: #14210d;
  --c-radius: 6px;
  --c-radius-pill: 999px;
  --c-rule-hair: 1px;
  --c-font-display: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --c-font-body: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}

/* ===== Base ===== */
html, body, [class*="css"], .stApp {
  font-family: var(--c-font-body) !important;
  color: var(--c-ink) !important;
  background: var(--c-paper) !important;
}

/* ===== Headers ===== */
.main-header {
  font-size: 2rem !important;
  font-weight: 700 !important;
  letter-spacing: -0.02em !important;
  color: var(--c-ink) !important;
  margin: 0 0 0.5rem 0 !important;
  text-align: center !important;
}

.sub-header {
  font-size: 1rem !important;
  color: var(--c-muted) !important;
  margin: 0 0 2rem 0 !important;
  text-align: center !important;
  font-weight: 400 !important;
}

.section-title {
  font-size: 1.25rem !important;
  font-weight: 700 !important;
  color: var(--c-ink) !important;
  margin: 0 0 1.25rem 0 !important;
  text-align: center !important;
}

/* ===== Sidebar ===== */
[data-testid="stSidebar"] {
  background: var(--c-paper-2) !important;
  border-right: var(--c-rule-hair) solid var(--c-rule) !important;
}

[data-testid="stSidebar"] .stMarkdown h1,
[data-testid="stSidebar"] .stMarkdown h2,
[data-testid="stSidebar"] .stMarkdown h3,
[data-testid="stSidebar"] .stMarkdown h4,
[data-testid="stSidebar"] .stMarkdown h5,
[data-testid="stSidebar"] .stMarkdown h6 {
  color: var(--c-ink) !important;
}

[data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] .stMarkdown span,
[data-testid="stSidebar"] .stMarkdown div {
  color: var(--c-ink-2) !important;
}

.sidebar-title {
  font-size: 1.125rem !important;
  font-weight: 700 !important;
  color: var(--c-ink) !important;
  margin-bottom: 1.25rem !important;
  display: flex !important;
  align-items: center !important;
  gap: 0.5rem !important;
}

.stSidebar .stRadio > div {
  background: transparent !important;
}

.stSidebar .stRadio > div > label {
  color: var(--c-ink-2) !important;
  font-size: 0.875rem !important;
}

.stSidebar .stRadio > div > label[data-checked="true"] {
  color: var(--c-accent) !important;
  font-weight: 600 !important;
}

/* ===== Métricas ===== */
.metric-card {
  background: var(--c-paper-2) !important;
  border: var(--c-rule-hair) solid var(--c-rule) !important;
  border-radius: var(--c-radius) !important;
  padding: 1rem !important;
  margin-bottom: 0.75rem !important;
}

.metric-label {
  font-size: 0.75rem !important;
  font-weight: 600 !important;
  color: var(--c-muted) !important;
  text-transform: uppercase !important;
  letter-spacing: 0.05em !important;
  margin-bottom: 0.5rem !important;
}

.metric-value {
  font-size: 1.5rem !important;
  font-weight: 700 !important;
  color: var(--c-ink) !important;
  margin: 0 !important;
}

.stMetric {
  background: transparent !important;
}

.stMetric > div {
  background: transparent !important;
  border: none !important;
}

.stMetric [data-testid="stMetricLabel"] {
  color: var(--c-muted) !important;
  font-size: 0.75rem !important;
  font-weight: 600 !important;
  text-transform: uppercase !important;
}

.stMetric [data-testid="stMetricValue"] {
  color: var(--c-ink) !important;
  font-size: 1.5rem !important;
  font-weight: 700 !important;
}

/* ===== Botones ===== */
.stButton > button {
  background: var(--c-accent) !important;
  color: var(--c-accent-ink) !important;
  border: 0 !important;
  border-radius: var(--c-radius-pill) !important;
  padding: 0.5rem 1rem !important;
  font-family: var(--c-font-body) !important;
  font-weight: 500 !important;
  font-size: 0.875rem !important;
  transition: background 0.2s ease-out !important;
  min-height: 44px !important;
  width: 100% !important;
}

.stButton > button:hover {
  background: var(--c-accent-hi) !important;
}

/* ===== Selectbox ===== */
.stSelectbox > div > div {
  background: var(--c-paper-2) !important;
  border: var(--c-rule-hair) solid var(--c-rule) !important;
  border-radius: var(--c-radius) !important;
  color: var(--c-ink) !important;
}

.stSelectbox > div > div > div {
  color: var(--c-ink) !important;
}

/* ===== Expander ===== */
.stExpander > div > div {
  background: var(--c-paper-2) !important;
  border: var(--c-rule-hair) solid var(--c-rule) !important;
  border-radius: var(--c-radius) !important;
}

/* ===== Chat ===== */
.stChatMessage {
  background: transparent !important;
  border: none !important;
  margin-bottom: 1rem !important;
}

[data-testid="stChatMessageContent"] {
  background: transparent !important;
  border: none !important;
  padding: 0 !important;
}

.chat-message {
  padding: 1rem 1.25rem !important;
  border-radius: var(--c-radius) !important;
  margin-bottom: 1rem !important;
  border: var(--c-rule-hair) solid var(--c-rule) !important;
}

.user-message {
  background: var(--c-paper-2) !important;
  border-left: var(--c-rule-hair) solid var(--c-accent) !important;
}

.assistant-message {
  background: var(--c-paper-3) !important;
  border-left: var(--c-rule-hair) solid var(--c-rule-2) !important;
}

/* ===== Badges de agente ===== */
.agent-badge {
  display: inline-flex !important;
  align-items: center !important;
  gap: 0.5rem !important;
  padding: 0.35rem 0.9rem !important;
  border-radius: var(--c-radius-pill) !important;
  font-size: 0.75rem !important;
  font-weight: 600 !important;
  margin-bottom: 0.75rem !important;
  text-transform: uppercase !important;
  letter-spacing: 0.05em !important;
}

.badge-orquestador {
  background: var(--c-paper-3) !important;
  color: var(--c-accent) !important;
  border: var(--c-rule-hair) solid var(--c-accent) !important;
}

.badge-investigador {
  background: var(--c-paper-3) !important;
  color: var(--c-ink) !important;
  border: var(--c-rule-hair) solid var(--c-rule-2) !important;
}

.badge-director {
  background: var(--c-paper-3) !important;
  color: var(--c-ink) !important;
  border: var(--c-rule-hair) solid var(--c-rule-2) !important;
}

.badge-redactor {
  background: var(--c-paper-3) !important;
  color: var(--c-ink) !important;
  border: var(--c-rule-hair) solid var(--c-rule-2) !important;
}

/* ===== Tarjetas de oportunidad ===== */
.opp-card {
  background: var(--c-paper-2) !important;
  border: var(--c-rule-hair) solid var(--c-rule) !important;
  border-radius: var(--c-radius) !important;
  padding: 1rem !important;
  margin-bottom: 0.75rem !important;
}

.opp-title {
  font-size: 0.95rem !important;
  font-weight: 700 !important;
  color: var(--c-ink) !important;
  margin: 0 0 0.5rem 0 !important;
}

.opp-meta {
  font-size: 0.8125rem !important;
  color: var(--c-muted) !important;
  margin: 0 !important;
}

/* ===== Kanban ===== */
.kanban-header {
  font-size: 0.75rem !important;
  font-weight: 600 !important;
  color: var(--c-muted) !important;
  text-transform: uppercase !important;
  letter-spacing: 0.1em !important;
  margin-bottom: 0.75rem !important;
  text-align: center !important;
}

/* ===== Utilidades ===== */
.text-muted { color: var(--c-muted) !important; font-size: 0.875rem !important; }
.text-center { text-align: center !important; }
.mt-3 { margin-top: 1.5rem !important; }
.mb-2 { margin-bottom: 0.5rem !important; }

/* Tarjetas de métricas de agente */
.agent-card {
  background: var(--c-paper-2) !important;
  border: var(--c-rule-hair) solid var(--c-rule) !important;
  border-radius: var(--c-radius) !important;
  padding: 1rem !important;
  margin-bottom: 0.75rem !important;
}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def inicializar_sistema():
    """Inicializar BD, embeddings y agente (cacheado)."""
    db = init_db("data/cava.duckdb")
    embeddings = get_embeddings()
    agente = CAVAAgent(db)
    return db, embeddings, agente


# ===== ÍCONOS SVG INLINE =====
# SVG inline funciona inmediatamente en Streamlit sin depender de JavaScript.

SVG_ICONS = {
    "building-2": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5l2 3h9l2-3h5a2 2 0 0 1 2 2z"></path><path d="M13 9V5m0 14V9m-7 6h14m-7 0v-6m0 0h7m-7 0v-3m-3 3v-6m0 0L9 5m-3 14l7-3m-7 3v6"/></svg>',
    "message-circle": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.5 8.5 0 0 1-8.5-8.5c0-4.5 3.3-8.3 7.9-8.3z"></path><path d="M18 13.5a16.4 16.4 0 0 1 5 1.7M9 13.5a16.4 16.4 0 0 1-5-1.7"/></svg>',
    "layout-dashboard": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"></rect><rect x="14" y="3" width="7" height="7"></rect><rect x="14" y="14" width="7" height="7"></rect><rect x="3" y="14" width="7" height="7"></rect></svg>',
    "activity": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline></svg>',
    "database": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" width="9" height="3"></ellipse><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3V5c0-1.66 4-3 9-3s9 1.34 9 3z"></path><path d="M3 10c0-1.66 4-3 9-3s9 1.34 9 3z"></path><ellipse cx="12" cy="19" width="9" height="3"></ellipse></svg>',
    "cpu": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2" ry="2"></rect><rect x="9.5" y="9.5" width="5" height="5" rx="1" ry="1"></rect><line x1="12" y1="4" x2="12.01" y2="4"></rect><line x1="12" y1="20" x2="12.01" y2="20"></line><line x1="4" y1="12" x2="4.01" y2="12"></line><line x1="20" y1="12" x2="20.01" y2="12"></line></svg>',
    "search": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>',
    "briefcase": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 4h-5.5l-1 1H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-5.5l1-1H20a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2Z"/></svg>',
    "file-text": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"></path><polyline points="13 2 13 9 20 9"></polyline></svg>',
    "tool": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-0.45 8.34L17.8 13c-1.1 0.9-2.3 1.3-3.5 1.2zM5 12l-1 1.3L3 13.7M7.4 7.8a2 2 0 0 1-0.1 2.8l-2.1 2.1a5.4 5.4 0 0 0-1.6 3.6L1 19.5l1.5 1.5L19.5 5l1.6-1.5a2 2 0 0 1 2.8 0l2.1 2.1a5.4 5.4 0 0 0 3.6 1.6l1.5-1.5z"/></svg>',
    "alert-triangle": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m10.29 3.86 1.95 4.3a.54.54 0 0 1-.28.94l-2.37 1.69a.54.54 0 0 1-.92 0l-2.37-1.69a.54.54 0 0 1-.28-.94l1.95-4.3a.54.54 0 0 1 1-.01z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
    "refresh-ccw": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 4v6h6m0 0v6m0 0L3 4m9 14l9-9"/></svg>',
    "bar-chart-3": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="20" x2="12" y2="10"></line><line x1="18" y1="20" x2="18" y2="4"></line><line x1="6" y1="20" x2="6" y2="16"></line></svg>',
    "circle": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle></svg>',
}

def svg_icon(name: str, size: str = "sm", color: str = None) -> str:
    """Generar HTML de ícono SVG inline."""
    svg = SVG_ICONS.get(name, SVG_ICONS["circle"])
    style = ""
    if color:
        style = f' style="color: {color};"'
    width = "20" if size == "md" else "16"
    return f'<span style="display:inline-flex; align-items:center; {style}">{svg.replace("width=\"20\" height=\"20\"", f"width=\"{width}\" height=\"{width}\"")}</span>'


def render_sidebar(db, agente):
    """Renderizar barra lateral con navegación y stats."""
    st.sidebar.markdown(f"""
    <div class="sidebar-title">
        {svg_icon("building-2", "md")} CAVA Agente Comercial
    </div>
    """, unsafe_allow_html=True)

    # Navegación con radio (texto plano, sin HTML en las opciones)
    st.sidebar.markdown("**Navegación**")

    nav_items = [
        ("message-circle", "Chat con Agente", "Chat"),
        ("layout-dashboard", "Dashboard Pipeline", "Dashboard"),
        ("activity", "Métricas Agentes", "Metricas"),
        ("database", "Explorar CRM", "CRM"),
    ]

    # Navegación con radio (texto plano - st.button escapa HTML)
    pagina = st.sidebar.radio(
        "",
        ["Chat con Agente", "Dashboard Pipeline", "Métricas Agentes", "Explorar CRM"],
        label_visibility="collapsed",
        index=["Chat", "Dashboard", "Metricas", "CRM"].index(st.session_state.get("pagina_activa", "Chat")),
    )

    # Mapear selección a clave
    mapa_pagina = {
        "Chat con Agente": "Chat",
        "Dashboard Pipeline": "Dashboard",
        "Métricas Agentes": "Metricas",
        "Explorar CRM": "CRM",
    }
    st.session_state["pagina_activa"] = mapa_pagina[pagina]

    st.sidebar.divider()

    # Stats rápidas
    st.sidebar.markdown("### Resumen Rápido")
    col1, col2 = st.sidebar.columns(2)
    with col1:
        st.metric(label="Empresas", value=db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0])
        st.metric(label="Oportunidades", value=db.conn.execute("SELECT COUNT(*) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')").fetchone()[0])
    with col2:
        st.metric(label="Contactos", value=db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0])
        valor_pipe = db.conn.execute("SELECT SUM(valor_estimado) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')").fetchone()[0]
        st.metric(label="Valor Pipeline", value=f"${valor_pipe:,.0f}" if valor_pipe else "$0")

    st.sidebar.divider()
    st.sidebar.caption("v0.1.0 — EP1/EP2/EP3 Integrated")

    return st.session_state.get("pagina_activa", "Chat")


def render_chat(agente):
    """Renderizar interfaz de chat con el agente."""
    st.markdown(f'<div class="main-header">{svg_icon("message-circle", "md")} Chat con Agente Comercial</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Asistente comercial impulsado por IA — Investigación, pipeline y propuestas</div>', unsafe_allow_html=True)

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    col1, col2 = st.columns([3, 1])
    with col1:
        lead_options = ["Nuevo lead (sin contexto)"] + [
            f"#{o['oportunidad_id']} {o['empresa_nombre']} ({o['etapa']})"
            for o in agente.db.obtener_pipeline()
        ]
        lead_seleccionado = st.selectbox("Contexto de oportunidad:", lead_options, key="lead_context")
    with col2:
        if st.button(f"{svg_icon('refresh-ccw', 'sm')} Reiniciar conversación", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()

    lead_id = None
    oportunidad_id = None
    if lead_seleccionado != "Nuevo lead (sin contexto)":
        try:
            oportunidad_id = int(lead_seleccionado.split()[0].replace("#", ""))
        except:
            pass

    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                if msg["role"] == "assistant":
                    agente_nombre = msg.get('agente', 'orquestador')
                    badge_class = f"badge-{agente_nombre}"
                    icono_map = {
                        "orquestador": "cpu",
                        "investigador": "search",
                        "director_comercial": "briefcase",
                        "redactor": "file-text",
                    }
                    icono_html = svg_icon(icono_map.get(agente_nombre, "circle"), "sm")
                    st.markdown(f'<span class="agent-badge {badge_class}">{icono_html} {agente_nombre.upper()}</span>', unsafe_allow_html=True)
                st.markdown(msg["content"])

    if prompt := st.chat_input("Escribe tu mensaje... (ej: 'Investiga la empresa TechFood Chile', 'Genera propuesta para opp #3', '¿Cómo va el pipeline?')"):
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Procesando..."):
                resultado = agente.procesar_mensaje(
                    mensaje=prompt,
                    lead_id=lead_id,
                    oportunidad_id=oportunidad_id
                )

            respuesta = resultado["respuesta"]
            agente_activo = resultado.get("agente_activo", "orquestador")

            badge_class = f"badge-{agente_activo}"
            icono_map = {
                "orquestador": "cpu",
                "investigador": "search",
                "director_comercial": "briefcase",
                "redactor": "file-text",
            }
            icono_html = svg_icon(icono_map.get(agente_activo, "circle"), "sm")
            st.markdown(f'<span class="agent-badge {badge_class}">{icono_html} {agente_activo.upper()}</span>', unsafe_allow_html=True)
            st.markdown(respuesta)

            tools = resultado.get("tools_usadas", [])
            if tools:
                st.markdown(f'<p class="text-muted mt-3">{svg_icon("tool", "sm")} Tools: {", ".join(tools)}</p>', unsafe_allow_html=True)
            if resultado.get("requiere_aprobacion"):
                st.markdown(f'<p class="text-muted mt-2">{svg_icon("alert-triangle", "sm")} Esta acción requiere aprobación humana</p>', unsafe_allow_html=True)

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": respuesta,
            "agente": agente_activo
        })


def render_dashboard_pipeline(db):
    """Renderizar dashboard de pipeline comercial."""
    st.markdown(f'<div class="main-header">{svg_icon("layout-dashboard", "md")} Dashboard Pipeline Comercial</div>', unsafe_allow_html=True)

    pipeline = db.obtener_pipeline()

    if not pipeline:
        st.info("No hay oportunidades en pipeline.")
        return

    col1, col2, col3, col4 = st.columns(4)
    total_valor = sum(o["valor_estimado"] for o in pipeline)
    total_ponderado = sum(o["valor_estimado"] * o["probabilidad"] / 100 for o in pipeline)

    with col1:
        st.metric(label="Oportunidades Activas", value=len(pipeline))
    with col2:
        st.metric(label="Valor Total", value=f"${total_valor:,.0f}")
    with col3:
        st.metric(label="Valor Ponderado", value=f"${total_ponderado:,.0f}")
    with col4:
        ganadas = db.conn.execute("SELECT COUNT(*), SUM(valor_estimado) FROM oportunidades WHERE etapa = 'cerrado_ganado'").fetchone()
        st.metric(label="Cerradas Ganadas", value=f"{ganadas[0]} (${ganadas[1]:,.0f})" if ganadas[0] else "0")

    st.divider()

    # Pipeline por etapas (Kanban visual)
    etapas_orden = ["nuevo", "contactado", "reunion", "propuesta", "negociacion"]
    cols = st.columns(len(etapas_orden))

    for i, etapa in enumerate(etapas_orden):
        with cols[i]:
            st.markdown(f'<div class="kanban-header">{etapa.upper().replace("_", " ")}</div>', unsafe_allow_html=True)
            opps_etapa = [o for o in pipeline if o["etapa"] == etapa]
            for opp in opps_etapa:
                st.markdown('<div class="opp-card">', unsafe_allow_html=True)
                st.markdown(f'<div class="opp-title">{opp["empresa_nombre"]}</div>', unsafe_allow_html=True)
                st.markdown(f'<p class="opp-meta">${opp["valor_estimado"]:,.0f} | {opp["probabilidad"]}% | {opp["prioridad"]}</p>', unsafe_allow_html=True)
                if st.button(f"Ver #{opp['oportunidad_id']}", key=f"view_{opp['oportunidad_id']}", use_container_width=True):
                    st.session_state["ver_oportunidad"] = opp["oportunidad_id"]
                st.markdown('</div>', unsafe_allow_html=True)

    st.divider()

    st.markdown(f'<div class="section-title">{svg_icon("bar-chart-3", "md")} Top 10 Oportunidades (Valor Ponderado)</div>', unsafe_allow_html=True)
    top_opp = sorted(pipeline, key=lambda x: x["valor_estimado"] * x["probabilidad"] / 100, reverse=True)[:10]

    for opp in top_opp:
        valor_pond = opp["valor_estimado"] * opp["probabilidad"] / 100
        with st.expander(f"#{opp['oportunidad_id']} {opp['empresa_nombre']} - ${valor_pond:,.0f} pond. ({opp['etapa']})"):
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Contacto:** {opp.get('contacto_nombre', 'N/A')} ({opp.get('contacto_email', 'N/A')})")
                st.write(f"**Industria:** {opp['industria']} | **Tamaño:** {opp['tamaño']}")
            with col2:
                st.write(f"**Valor:** ${opp['valor_estimado']:,.0f} | **Prob:** {opp['probabilidad']}%")
                st.write(f"**Prioridad:** {opp['prioridad']} | **Cierre est.:** {opp['fecha_cierre_estimada']}")


def render_metricas_agentes(agente):
    """Renderizar métricas de uso de agentes."""
    st.markdown(f'<div class="main-header">{svg_icon("activity", "md")} Métricas de Agentes (Observabilidad)</div>', unsafe_allow_html=True)

    stats = agente.obtener_estadisticas()

    agentes_info = [
        ("orquestador", "Orquestador", "cpu", "Coordina y enruta"),
        ("investigador", "Investigador", "search", "Investiga leads/mercado"),
        ("director_comercial", "Director Comercial", "briefcase", "Gestiona pipeline"),
        ("redactor", "Redactor", "file-text", "Genera propuestas/emails"),
    ]

    cols = st.columns(2)
    for i, (key, titulo, icono_name, desc) in enumerate(agentes_info):
        with cols[i % 2]:
            s = stats.get(key, {})
            st.markdown('<div class="agent-card">', unsafe_allow_html=True)
            st.markdown(f"""
            <div style="display:flex; align-items:center; gap:0.75rem; margin-bottom:0.75rem;">
                {svg_icon(icono_name, "md")}
                <div>
                    <div style="font-weight:700; font-size:1rem; color:var(--c-ink);">{titulo}</div>
                    <div style="font-size:0.8rem; color:var(--c-muted);">{desc}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            m1, m2, m3 = st.columns(3)
            with m1:
                st.metric(label="Ejecuciones", value=s.get("total_ejecuciones", 0))
            with m2:
                st.metric(label="Latencia Avg", value=f"{s.get('latencia_promedio_ms', 0):.0f} ms")
            with m3:
                st.metric(label="Tasa Éxito", value=f"{s.get('tasa_exito', 0)*100:.1f}%")
            st.markdown(f'<p class="text-muted mt-2">{svg_icon("refresh-ccw", "sm")} Tokens: {s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0):,}</p>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)


def render_explorar_crm(db):
    """Renderizar explorador de CRM."""
    st.markdown(f'<div class="main-header">{svg_icon("database", "md")} Explorar CRM</div>', unsafe_allow_html=True)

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


def main():
    """Función principal de la app Streamlit."""
    # Inicializar página activa si no existe
    if "pagina_activa" not in st.session_state:
        st.session_state["pagina_activa"] = "Chat"

    db, embeddings, agente = inicializar_sistema()
    pagina = render_sidebar(db, agente)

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