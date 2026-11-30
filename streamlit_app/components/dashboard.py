"""
Componente de dashboard de pipeline comercial.
Muestra métricas principales, Kanban por etapas y top 10 oportunidades.
"""

import streamlit as st
from src.rag.database import CAVADatabase
from streamlit_app.utils.icons import icon


def render_dashboard_pipeline(db: CAVADatabase):
    """
    Renderizar dashboard de pipeline comercial.

    Args:
        db: Instancia de base de datos CAVADatabase
    """
    st.markdown(
        f'<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        f'{icon("dashboard")} Dashboard Pipeline Comercial</div>',
        unsafe_allow_html=True,
    )

    # Obtener datos con manejo de errores
    try:
        pipeline = db.obtener_pipeline()
    except Exception as e:
        st.error(f"Error cargando pipeline: {e}")
        return

    if not pipeline:
        st.info("No hay oportunidades en pipeline.")
        return

    # Métricas principales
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
        try:
            ganadas = db.conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(valor_estimado), 0) FROM oportunidades WHERE etapa = 'cerrado_ganado'"
            ).fetchone()
            ganadas_val = ganadas[1] if ganadas and ganadas[1] else 0
            st.metric(
                label="Cerradas Ganadas",
                value=f"{ganadas[0]} (${ganadas_val:,.0f})" if ganadas[0] else "0",
            )
        except Exception:
            st.metric(label="Cerradas Ganadas", value="—")

    st.divider()

    # Pipeline por etapas (Kanban visual)
    etapas_orden = ["nuevo", "contactado", "reunion", "propuesta", "negociacion"]
    cols = st.columns(len(etapas_orden))

    for i, etapa in enumerate(etapas_orden):
        with cols[i]:
            st.markdown(
                f'<div style="font-size:0.75rem; font-weight:600; color:#6b7280; text-transform:uppercase; letter-spacing:0.1em; margin-bottom:0.75rem; text-align:center;">'
                f"{etapa.upper().replace('_', ' ')}</div>",
                unsafe_allow_html=True,
            )
            opps_etapa = [o for o in pipeline if o["etapa"] == etapa]
            for opp in opps_etapa:
                st.markdown(
                    '<div style="background-color:#121826; border:1px solid #2a3446; border-radius:6px; padding:1rem; margin-bottom:0.75rem;">',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div style="font-size:0.95rem; font-weight:700; color:#e8eaf2; margin:0 0 0.5rem 0;">{opp["empresa_nombre"]}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<p style="font-size:0.8125rem; color:#6b7280; margin:0;">${opp["valor_estimado"]:,.0f} | {opp["probabilidad"]}% | {opp["prioridad"]}</p>',
                    unsafe_allow_html=True,
                )
                if st.button(
                    f"Ver #{opp['oportunidad_id']}",
                    key=f"view_{opp['oportunidad_id']}",
                    use_container_width=True,
                ):
                    st.session_state["ver_oportunidad"] = opp["oportunidad_id"]
                st.markdown("</div>", unsafe_allow_html=True)

    st.divider()

    # Top 10 oportunidades por valor ponderado
    st.markdown(
        f'<div style="font-size:1.25rem; font-weight:700; color:#e8eaf2; margin:0 0 1.25rem 0; text-align:center;">'
        f'{icon("bar_chart")} Top 10 Oportunidades (Valor Ponderado)</div>',
        unsafe_allow_html=True,
    )
    top_opp = sorted(
        pipeline,
        key=lambda x: x["valor_estimado"] * x["probabilidad"] / 100,
        reverse=True,
    )[:10]

    for opp in top_opp:
        valor_pond = opp["valor_estimado"] * opp["probabilidad"] / 100
        with st.expander(
            f"#{opp['oportunidad_id']} {opp['empresa_nombre']} - ${valor_pond:,.0f} pond. ({opp['etapa']})"
        ):
            col1, col2 = st.columns(2)
            with col1:
                st.write(
                    f"**Contacto:** {opp.get('contacto_nombre', 'N/A')} ({opp.get('contacto_email', 'N/A')})"
                )
                st.write(f"**Industria:** {opp['industria']} | **Tamaño:** {opp['tamaño']}")
            with col2:
                st.write(f"**Valor:** ${opp['valor_estimado']:,.0f} | **Prob:** {opp['probabilidad']}%")
                st.write(f"**Prioridad:** {opp['prioridad']} | **Cierre est.:** {opp['fecha_cierre_estimada']}")
