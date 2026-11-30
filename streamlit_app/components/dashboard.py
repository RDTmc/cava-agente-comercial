"""
Dashboard estilo Linear.app
Pipeline visual tipo Kanban con cards interactivas.
Cada card muestra oportunidad activa + detalle expandible con contexto real.
Top oportunidades con analisis instantaneo via agente.
"""

import streamlit as st
from src.rag.database import CAVADatabase


# ============================================================
# CSS ajustes finos del dashboard
# ============================================================
def _inject_css():
    st.markdown(
        """
        <style>
        /* Kolens mas angostas para kanban */
        [data-testid="stColumn"] > div {
            max-width: 100% !important;
        }
        /* Cards sin borde excesivo */
        [data-testid="stExpander"] > div > div {
            border: 1px solid rgba(255, 255, 255, 0.06) !important;
            border-radius: 8px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# Pipeline por etapas (Kanban interactivo)
# ============================================================
_ETAPAS = ["nuevo", "contactado", "reunion", "propuesta", "negociacion"]
_ETAPA_LABELS = {
    "nuevo": "Nuevo",
    "contactado": "Contactado",
    "reunion": "Reunion",
    "propuesta": "Propuesta",
    "negociacion": "Negociacion",
}
_ETAPA_INDICATORS = {
    "nuevo": ":material/layers:",
    "contactado": ":material/phone_android:",
    "reunion": ":material/event_seat:",
    "propuesta": ":material/description:",
    "negociacion": ":material/handshake:",
}


def _render_kanban_cards(pipeline):
    """Renderizar columnas Kanban con cards accionables."""
    cols = st.columns(len(_ETAPAS))

    for i, etapa in enumerate(_ETAPAS):
        with cols[i]:
            label = _ETAPA_LABELS[etapa]
            indicator = _ETAPA_INDICATORS[etapa]
            opps_etapa = [o for o in pipeline if o.get("etapa") == etapa]

            # Encabezado de columna compacto
            col_count, col_valor = st.columns([1, 1])
            with col_count:
                st.markdown(
                    f'<span style="font-size:0.6875rem;font-weight:600;color:#9ca3af;'
                    f'letter-spacing:0.05em;">{indicator} {label}</span>'
                    ' ',
                    unsafe_allow_html=True,
                )
                st.metric("", len(opps_etapa), label_visibility="collapsed")
            with col_valor:
                total = sum(o.get("valor_estimado", 0) for o in opps_etapa)
                st.metric("", f"${total:,}" if total else "—", label_visibility="collapsed")

            st.divider()

            # Cards de oportunidades con detalle interactivo
            for opp in opps_etapa:
                opp_id = opp.get("oportunidad_id", "")
                empresa = opp.get("empresa_nombre", "")
                valor = opp.get("valor_estimado", 0)
                prob = opp.get("probabilidad", 0)
                prioridad = opp.get("prioridad", "")

                with st.container():
                    # Card principal — titulo + info rapida
                    card_col = st.columns([4, 1, 1.5])

                    with card_col[0]:
                        st.markdown(
                            f'<div style="font-size:0.8125rem;font-weight:600;color:#fff;margin:0;"'
                            ">{empresa}</div>",
                            unsafe_allow_html=True,
                        )

                    # Prioridad como badge colorido
                    prior_colors = {
                        "alta": "#f59e0b",
                        "media": "#60a5fa",
                        "baja": "#6b7280",
                    }
                    p_color = prior_colors.get(str(prioridad).lower(), "#6b7280")
                    with card_col[1]:
                        st.markdown(
                            f'<div style="width:6px;height:6px;border-radius:50%;'
                            f'background-color:{p_color};"></div>',
                            unsafe_allow_html=True,
                        )

                    with card_col[2]:
                        val_m = valor / 1_000_000
                        st.markdown(
                            '<span style="font-size:0.6875rem;color:#9ca3af;">'
                            f'${val_m:.1f}M</span>',
                            unsafe_allow_html=True,
                        )

                    # Progreso visual (barra de probabilidad)
                    st.progress(prob / 100, label=f"{prob}%")

                    # Boton de accion directa
                    btn_col = st.columns(2)
                    with btn_col[0]:
                        if st.button(
                            ":material/visibility: Detalle",
                            key=f"det_{opp_id}",
                            use_container_width=True,
                            type="secondary",
                        ):
                            st.session_state[f"_detail_{opp_id}"] = (
                                st.session_state.get(f"_detail_{opp_id}", False)
                            )

                    with btn_col[1]:
                        if st.button(
                            ":material/trending_up: Analizar",
                            key=f"anal_{opp_id}",
                            use_container_width=True,
                            type="secondary",
                        ):
                            st.session_state["_analizar_opp"] = opp_id

                    # Expandable de detalle completo (solo visible si se clickeo)
                    if st.session_state.get(f"_detail_{opp_id}", False):
                        with st.expander("Detalles completos"):
                            _show_opportunity_detail(opp)

    return pipeline


def _show_opportunity_detail(opp):
    """Mostrar detalles completos de una oportunidad."""
    cols = st.columns(2)

    with cols[0]:
        st.caption("Empresa")
        st.write(opp.get("empresa_nombre", "N/A"))
        st.caption("Industria")
        st.write(opp.get("industria", "N/A"))
        st.caption("Contacto")
        st.write(opp.get("contacto_nombre", "N/A"))

    with cols[1]:
        st.caption("Valor")
        v = opp.get("valor_estimado", 0)
        st.write(f"${v:,.0f}" if v else "—")
        st.caption("Probabilidad")
        st.write(f"{opp.get('probabilidad', 0)}%")
        st.caption("Etapa")
        st.write(opp.get("etapa", "").replace("_", " ").title())
        st.caption("Fecha cierre estimada")
        st.write(opp.get("fecha_cierre_estimada", "N/A"))


# ============================================================
# Top oportunidades + analisis con agente
# ============================================================
def _render_top_opportunities(pipeline):
    """Top 10 oportunidades con acceso directo a analisis del agente."""
    top_opp = sorted(
        pipeline,
        key=lambda x: x.get("valor_estimado", 0) * x.get("probabilidad", 0) / 100,
        reverse=True,
    )[:10]

    if not top_opp:
        return

    st.divider()

    st.markdown(
        '<span style="font-size:0.8125rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;">Top oportunidades por valor ponderado</span>',
        unsafe_allow_html=True,
    )

    # Tabla compacta
    table_data = []
    for opp in top_opp:
        val_pond = opp.get("valor_estimado", 0) * opp.get("probabilidad", 0) / 100
        table_data.append({
            "#": opp.get("oportunidad_id", ""),
            "Empresa": opp.get("empresa_nombre", ""),
            "Valor": f"${opp.get('valor_estimado', 0):,.0f}",
            "Ponderado": f"${val_pond:,.0f}",
            "Prob": f"{opp.get('probabilidad', 0)}%",
            "Etapa": opp.get("etapa", "").replace("_", " "),
        })

    st.dataframe(table_data, hide_index=True, height=350, use_container_width=True)

    # Accion rapida sobre la seleccionada
    sel = st.selectbox(
        "Seleccionar oportunidad para analizar con el agente:",
        [f"#{o['oportunidad_id']} {o['empresa_nombre']}" for o in top_opp],
        key="top_op_selector",
        label_visibility="collapsed",
    )

    if sel and any(o["empresa_nombre"] in sel for o in top_opp):
        if st.button(":material/lightbulb: Generar insight automatico", use_container_width=True):
            # Construir prompt para el agente
            st.session_state._analyzing = True
            for opp in top_opp:
                if opp["empresa_nombre"] in sel:
                    st.session_state._opp_to_analyze = opp
                    break


def render_dashboard_pipeline(db: CAVADatabase):
    """
    Renderizar dashboard completo de pipeline comercial.

    Args:
        db: Instancia de base de datos CAVADatabase
    """
    _inject_css()

    st.markdown(
        '<div style="font-size:1.5rem;font-weight:700;color:#fff;'
        'letter-spacing:-0.02em;margin:0 0 6px 0;">'
        "CAVA Pipeline</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p style="font-size:0.8125rem;color:#9ca3af;margin:0 0 16px 0;">'
        "Vista completa del pipeline comercial con oportunidades activas."
        "</p>",
        unsafe_allow_html=True,
    )

    try:
        pipeline = db.obtener_pipeline()
    except Exception as e:
        st.error(f"Error cargando pipeline: {e}")
        return

    if not pipeline:
        st.info("No hay oportunidades en pipeline.")
        return

    # ── Metricas principales ───────────────────────────────
    cols = st.columns(4)
    total_valor = sum(o.get("valor_estimado", 0) for o in pipeline)
    total_pond = sum(o.get("valor_estimado", 0) * o.get("probabilidad", 0) / 100 for o in pipeline)

    with cols[0]:
        st.metric("Activas", len(pipeline))
    with cols[1]:
        st.metric("Valor Total", f"${total_valor:,.0f}")
    with cols[2]:
        st.metric("Valor Ponderado", f"${total_pond:,.0f}")
    with cols[3]:
        try:
            ganadas = db.conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(valor_estimado), 0) FROM oportunidades WHERE etapa = 'cerrado_ganado'"
            ).fetchone()
            gv = ganadas[1] if ganadas and ganadas[1] else 0
            st.metric("Ganadas", f"{ganadas[0]} (${gv:,.0f})" if ganadas[0] else "0")
        except Exception:
            st.metric("Ganadas", "—")

    st.divider()

    # ── Kanban interactivo ─────────────────────────────────
    _render_kanban_cards(pipeline)

    # ── Top oportunidades ──────────────────────────────────
    _render_top_opportunities(pipeline)
