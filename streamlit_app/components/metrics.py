"""
Componente de métricas de observabilidad de agentes.
Muestra estadísticas de uso por agente: ejecuciones, latencia, tasa éxito, tokens.
"""

import streamlit as st
from src.agent.core import CAVAAgent


def render_metricas_agentes(agente: CAVAAgent):
    """
    Renderizar métricas de uso de agentes.

    Args:
        agente: Instancia de CAVAAgent
    """
    st.markdown(
        '<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        "Métricas de Agentes (Observabilidad)</div>",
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

    cards = []
    for key, titulo, icono_name, desc in agentes_info:
        s = stats.get(key, {})

        ejecuciones = s.get("total_ejecuciones", 0)
        lat = s.get("latencia_promedio_ms", 0)
        lat_str = f"{lat:.0f} ms" if lat > 0 else "—"
        tasa = s.get("tasa_exito", 0) * 100
        tasa_str = f"{tasa:.1f}%" if ejecuciones else "—"
        total_tokens = s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0)
        tokens_html = (
            f'<div style="font-size:0.75rem;color:#6b7280;margin-top:10px;">Tokens: {total_tokens:,}</div>'
            if total_tokens
            else ""
        )

        # Un solo div raiz por markdown (los divs abiertos/cerrados en markdowns
        # separados quedan como contenedores sueltos -> franjas vacias).
        cards.append(
            '<div style="background:#121826;border:1px solid #2a3446;border-radius:6px;'
            'padding:16px 16px 14px 16px;height:100%;box-sizing:border-box;">'
            f'<div style="font-weight:700;font-size:0.9375rem;color:#e8eaf2;">{titulo}</div>'
            f'<div style="font-size:0.75rem;color:#a5a9b8;margin-bottom:12px;">{desc}</div>'
            '<div style="display:flex;gap:24px;">'
            '<div>'
            '<div style="font-size:0.6875rem;color:#6b7280;">Ejecuciones</div>'
            f'<div style="font-size:1.25rem;font-weight:600;color:#e8eaf2;">{ejecuciones}</div>'
            '</div>'
            '<div>'
            '<div style="font-size:0.6875rem;color:#6b7280;">Latencia Avg</div>'
            f'<div style="font-size:1.25rem;font-weight:600;color:#e8eaf2;">{lat_str}</div>'
            '</div>'
            '<div>'
            '<div style="font-size:0.6875rem;color:#6b7280;">Tasa Éxito</div>'
            f'<div style="font-size:1.25rem;font-weight:600;color:#e8eaf2;">{tasa_str}</div>'
            '</div>'
            '</div>'
            f'{tokens_html}'
            '</div>'
        )

    # Cuadricula 2x2: celdas de tamano igual (1fr) independiente del contenido;
    # cada tarjeta llena su celda (height:100%) y el contenido se adapta a ella.
    grid = (
        '<div style="display:grid;grid-template-columns:repeat(2,1fr);'
        'grid-template-rows:repeat(2,1fr);gap:12px;align-items:stretch;">'
        + "".join(cards)
        + "</div>"
    )
    st.markdown(grid, unsafe_allow_html=True)
