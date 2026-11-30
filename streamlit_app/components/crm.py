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

        # Filtro de búsqueda por nombre/industria/ciudad
        filtro = st.text_input(
            "Buscar", placeholder="Filtrar por nombre, industria o ciudad…"
        )
        if filtro:
            f = filtro.lower()
            empresas = [
                emp for emp in empresas
                if f in str(emp.get("nombre", "")).lower()
                or f in str(emp.get("industria", "")).lower()
                or f in str(emp.get("ciudad", "")).lower()
            ]

        # Ordenar por Score descendente (los mejores leads primero)
        empresas.sort(key=lambda e: float(e.get("score_calidad") or 0), reverse=True)

        st.caption("Score de fit: calidad de match con CAVA, 0–100")

        if not empresas:
            st.info("Sin resultados para la búsqueda.")
        else:
            # Badge de score con color semántico: verde >=80, ámbar 60-79, gris <60
            def _badge_score(score: float) -> str:
                if score >= 80:
                    color, bg, borde = "#4ade80", "rgba(74,222,128,0.12)", "rgba(74,222,128,0.35)"
                elif score >= 60:
                    color, bg, borde = "#fbbf24", "rgba(251,191,36,0.12)", "rgba(251,191,36,0.35)"
                else:
                    color, bg, borde = "#9ca3af", "rgba(156,163,175,0.12)", "rgba(156,163,175,0.35)"
                return (
                    f'<span style="display:inline-block;background:{bg};color:{color};'
                    f'border:1px solid {borde};border-radius:999px;padding:2px 10px;'
                    f'font-size:0.75rem;font-weight:600;">{score:.0f}</span>'
                )

            cards = []
            for emp in empresas:
                score = float(emp.get("score_calidad") or 0)
                region = emp.get("region") or "—"
                ciudad = emp.get("ciudad") or ""
                ubic = f"{ciudad}, {region}".strip(", ") if ciudad else region
                tam = emp.get("tamaño") or "—"
                ind = emp.get("industria") or "—"
                cards.append(
                    '<div class="crm-card" style="background:#121826;border:1px solid #2a3446;'
                    'border-radius:6px;padding:14px 16px;height:100%;box-sizing:border-box;">'
                    '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">'
                    f'<div style="font-weight:700;font-size:0.9375rem;color:#e8eaf2;line-height:1.3;">{emp.get("nombre", "—")}</div>'
                    f'{_badge_score(score)}'
                    '</div>'
                    f'<div style="font-size:0.75rem;color:#a5a9b8;margin-top:6px;">{ind} · {tam} · {ubic}</div>'
                    f'<div style="font-size:0.75rem;color:#6b7280;margin-top:10px;line-height:1.45;">{emp.get("descripcion", "")}</div>'
                    '</div>'
                )

            # Cuadrícula ecuanime 3 columnas: un solo grid con celdas 1fr —
            # todas las filas quedan con la misma altura entre sí.
            st.markdown(
                '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;align-items:stretch;">'
                + "".join(cards) + "</div>",
                unsafe_allow_html=True,
            )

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
