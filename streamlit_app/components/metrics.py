"""
Componente de métricas de observabilidad de agentes.
Muestra estadísticas de uso por agente: ejecuciones, latencia, tasa éxito, tokens.
"""

import streamlit as st
from src.agent.core import CAVAAgent
from streamlit_app.utils.icons import icon


def render_metricas_agentes(agente: CAVAAgent):
    """
    Renderizar métricas de uso de agentes.

    Args:
        agente: Instancia de CAVAAgent
    """
    st.markdown(f'<div class="main-header">{icon("activity")} Métricas de Agentes (Observabilidad)</div>', unsafe_allow_html=True)

    stats = agente.obtener_estadisticas()

    # Tarjetas por agente
    agentes_info = [
        ("orquestador", "Orquestador", "cpu", "Coordina y enruta"),
        ("investigador", "Investigador", "search", "Investiga leads/mercado"),
        ("director_comercial", "Director Comercial", "work", "Gestiona pipeline"),
        ("redactor", "Redactor", "edit", "Genera propuestas/emails"),
    ]

    cols = st.columns(2)
    for i, (key, titulo, icono_name, desc) in enumerate(agentes_info):
        with cols[i % 2]:
            s = stats.get(key, {})
            st.markdown('<div class="agent-card">', unsafe_allow_html=True)
            st.markdown(f"""
            <div style="display:flex; align-items:center; gap:0.75rem; margin-bottom:0.75rem;">
                {icon(icono_name)}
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
            st.markdown(f'<p class="text-muted mt-2">{icon("refresh")} Tokens: {s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0):,}</p>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)