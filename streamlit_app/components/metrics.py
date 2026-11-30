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
    st.markdown(
        f'<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        f'{icon("activity")} Métricas de Agentes (Observabilidad)</div>',
        unsafe_allow_html=True,
    )

    try:
        stats = agente.obtener_estadisticas()
    except Exception as e:
        st.error(f"Error cargando métricas: {e}")
        return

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

            st.markdown(
                '<div style="background-color:#121826; border:1px solid #2a3446; border-radius:6px; padding:1rem; margin-bottom:0.75rem;">',
                unsafe_allow_html=True,
            )

            st.markdown(
                f'<div style="display:flex; align-items:center; gap:0.75rem; margin-bottom:0.75rem;">'
                f'{icon(icono_name)}'
                f'<div>'
                f'<div style="font-weight:700; font-size:1rem; color:#e8eaf2;">{titulo}</div>'
                f'<div style="font-size:0.8rem; color:#a5a9b8;">{desc}</div>'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

            m1, m2, m3 = st.columns(3)
            with m1:
                st.metric(label="Ejecuciones", value=s.get("total_ejecuciones", 0))
            with m2:
                st.metric(label="Latencia Avg", value=f"{s.get('latencia_promedio_ms', 0):.0f} ms")
            with m3:
                st.metric(label="Tasa Éxito", value=f"{s.get('tasa_exito', 0) * 100:.1f}%")

            total_tokens = s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0)
            st.markdown(
                f'<p style="color:#6b7280; font-size:0.875rem; margin-top:0.5rem;">'
                f'{icon("refresh")} Tokens: {total_tokens:,}</p>',
                unsafe_allow_html=True,
            )

            st.markdown("</div>", unsafe_allow_html=True)
