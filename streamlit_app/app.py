"""
Streamlit App: CAVA Agente Comercial - Chat + Dashboard.
Interfaz unificada para interactuar con el agente y ver métricas.
"""

import streamlit as st
import sys
from pathlib import Path

# Añadir src al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent.core import CAVAAgent
from src.rag.database import init_db, get_db
from src.rag.embeddings import get_embeddings

# Configuración de página
st.set_page_config(
    page_title="CAVA Agente Comercial",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1a1a1a;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: #f8f9fa;
        border-radius: 12px;
        padding: 1.5rem;
        border: 1px solid #e9ecef;
    }
    .chat-message {
        padding: 1rem;
        border-radius: 12px;
        margin-bottom: 1rem;
    }
    .user-message {
        background: #e3f2fd;
        border-left: 4px solid #1976d2;
    }
    .assistant-message {
        background: #f3e5f5;
        border-left: 4px solid #7b1fa2;
    }
    .agent-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-bottom: 0.5rem;
    }
    .badge-orquestador { background: #fff3e0; color: #e65100; }
    .badge-investigador { background: #e8f5e9; color: #2e7d32; }
    .badge-director { background: #fce4ec; color: #c2185b; }
    .badge-redactor { background: #e3f2fd; color: #1565c0; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def inicializar_sistema():
    """Inicializar BD, embeddings y agente (cacheado)."""
    db = init_db("data/cava.duckdb")
    embeddings = get_embeddings()
    agente = CAVAAgent(db)
    return db, embeddings, agente


def render_sidebar(db, agente):
    """Renderizar barra lateral con navegación y stats."""
    st.sidebar.markdown("## 🎯 CAVA Agente Comercial")

    pagina = st.sidebar.radio(
        "Navegación",
        ["💬 Chat con Agente", "📊 Dashboard Pipeline", "📈 Métricas Agentes", "🔍 Explorar CRM"],
        label_visibility="collapsed"
    )

    st.sidebar.divider()

    # Stats rápidas
    st.sidebar.markdown("### 📈 Resumen Rápido")
    col1, col2 = st.sidebar.columns(2)
    with col1:
        st.metric("Empresas", db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0])
        st.metric("Oportunidades", db.conn.execute("SELECT COUNT(*) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')").fetchone()[0])
    with col2:
        st.metric("Contactos", db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0])
        valor_pipe = db.conn.execute("SELECT SUM(valor_estimado) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')").fetchone()[0]
        st.metric("Valor Pipeline", f"${valor_pipe:,.0f}" if valor_pipe else "$0")

    st.sidebar.divider()
    st.sidebar.caption("v0.1.0 - EP1/EP2/EP3 Integrated")

    return pagina


def render_chat(agente):
    """Renderizar interfaz de chat con el agente."""
    st.markdown('<div class="main-header">💬 Chat con Agente Comercial</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Habla con el orquestador, investigador, director comercial o redactor</div>', unsafe_allow_html=True)

    # Inicializar historial en session_state
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Selector de lead/oportunidad para contexto
    col1, col2 = st.columns([3, 1])
    with col1:
        lead_options = ["Nuevo lead (sin contexto)"] + [
            f"#{o['id']} {o['empresa_nombre']} ({o['etapa']})"
            for o in agente.db.obtener_pipeline()
        ]
        lead_seleccionado = st.selectbox("Contexto de oportunidad:", lead_options, key="lead_context")
    with col2:
        if st.button("🗑️ Limpiar chat", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()

    # Extraer IDs si hay selección
    lead_id = None
    oportunidad_id = None
    if lead_seleccionado != "Nuevo lead (sin contexto)":
        try:
            oportunidad_id = int(lead_seleccionado.split()[0].replace("#", ""))
        except:
            pass

    # Mostrar historial
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                if msg["role"] == "assistant":
                    badge_class = f"badge-{msg.get('agente', 'orquestador')}"
                    st.markdown(f'<span class="agent-badge {badge_class}">{msg.get("agente", "orquestador").upper()}</span>', unsafe_allow_html=True)
                st.markdown(msg["content"])

    # Input de chat
    if prompt := st.chat_input("Escribe tu mensaje... (ej: 'Investiga la empresa TechFood Chile', 'Genera propuesta para opp #3', '¿Cómo va el pipeline?')"):
        # Añadir mensaje usuario
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Procesar con agente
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
            st.markdown(f'<span class="agent-badge {badge_class}">{agente_activo.upper()}</span>', unsafe_allow_html=True)
            st.markdown(respuesta)

            # Mostrar metadata si hay tools usadas
            tools = resultado.get("tools_usadas", [])
            if tools:
                st.caption(f"🔧 Tools: {', '.join(tools)}")
            if resultado.get("requiere_aprobacion"):
                st.warning("⚠️ Esta acción requiere aprobación humana")

        # Añadir a historial
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": respuesta,
            "agente": agente_activo
        })


def render_dashboard_pipeline(db):
    """Renderizar dashboard de pipeline comercial."""
    st.markdown('<div class="main-header">📊 Dashboard Pipeline Comercial</div>', unsafe_allow_html=True)

    # Obtener datos
    pipeline = db.obtener_pipeline()

    if not pipeline:
        st.info("No hay oportunidades en pipeline.")
        return

    # Métricas principales
    col1, col2, col3, col4 = st.columns(4)
    total_valor = sum(o["valor_estimado"] for o in pipeline)
    total_ponderado = sum(o["valor_estimado"] * o["probabilidad"] / 100 for o in pipeline)

    with col1:
        st.metric("Oportunidades Activas", len(pipeline))
    with col2:
        st.metric("Valor Total", f"${total_valor:,.0f}")
    with col3:
        st.metric("Valor Ponderado", f"${total_ponderado:,.0f}")
    with col4:
        ganadas = db.conn.execute("SELECT COUNT(*), SUM(valor_estimado) FROM oportunidades WHERE etapa = 'cerrado_ganado'").fetchone()
        st.metric("Cerradas Ganadas", f"{ganadas[0]} (${ganadas[1]:,.0f})" if ganadas[0] else "0")

    st.divider()

    # Pipeline por etapas (Kanban visual)
    etapas_orden = ["nuevo", "contactado", "reunion", "propuesta", "negociacion"]
    cols = st.columns(len(etapas_orden))

    for i, etapa in enumerate(etapas_orden):
        with cols[i]:
            st.markdown(f"### {etapa.upper().replace('_', ' ')}")
            opps_etapa = [o for o in pipeline if o["etapa"] == etapa]
            for opp in opps_etapa:
                with st.container(border=True):
                    st.markdown(f"**{opp['empresa_nombre']}**")
                    st.caption(f"${opp['valor_estimado']:,.0f} | {opp['probabilidad']}% | {opp['prioridad']}")
                    if st.button(f"Ver #{opp['oportunidad_id']}", key=f"view_{opp['oportunidad_id']}", use_container_width=True):
                        st.session_state["ver_oportunidad"] = opp["oportunidad_id"]

    st.divider()

    # Top 10 oportunidades por valor ponderado
    st.markdown("### 🎯 Top 10 Oportunidades (Valor Ponderado)")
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
    st.markdown('<div class="main-header">📈 Métricas de Agentes (Observabilidad)</div>', unsafe_allow_html=True)

    stats = agente.obtener_estadisticas()

    # Tarjetas por agente
    agentes_info = [
        ("orquestador", "🎭 Orquestador", "Coordina y enruta"),
        ("investigador", "🔍 Investigador", "Investiga leads/mercado"),
        ("director_comercial", "📋 Director Comercial", "Gestiona pipeline"),
        ("redactor", "✍️ Redactor", "Genera propuestas/emails"),
    ]

    cols = st.columns(2)
    for i, (key, titulo, desc) in enumerate(agentes_info):
        with cols[i % 2]:
            s = stats.get(key, {})
            with st.container(border=True):
                st.markdown(f"### {titulo}")
                st.caption(desc)
                m1, m2, m3 = st.columns(3)
                with m1:
                    st.metric("Ejecuciones", s.get("total_ejecuciones", 0))
                with m2:
                    st.metric("Latencia Avg", f"{s.get('latencia_promedio_ms', 0):.0f} ms")
                with m3:
                    st.metric("Tasa Éxito", f"{s.get('tasa_exito', 0)*100:.1f}%")
                st.caption(f"Tokens: {s.get('total_tokens_entrada', 0) + s.get('total_tokens_salida', 0):,}")


def render_explorar_crm(db):
    """Renderizar explorador de CRM."""
    st.markdown('<div class="main-header">🔍 Explorar CRM</div>', unsafe_allow_html=True)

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
    # Inicializar sistema
    db, embeddings, agente = inicializar_sistema()

    # Sidebar
    pagina = render_sidebar(db, agente)

    # Renderizar página seleccionada
    if pagina == "💬 Chat con Agente":
        render_chat(agente)
    elif pagina == "📊 Dashboard Pipeline":
        render_dashboard_pipeline(db)
    elif pagina == "📈 Métricas Agentes":
        render_metricas_agentes(agente)
    elif pagina == "🔍 Explorar CRM":
        render_explorar_crm(db)


if __name__ == "__main__":
    main()