"""
Dashboard estilo Linear.app
Pipeline visual tipo Kanban con cards compactas accionables.
Sin wrappers de st.container/st.columns por card — todo HTML plano + CSS.
Top oportunidades con analisis instantaneo via agente.
"""

import streamlit as st
from typing import List, Dict
from src.rag.database import CAVADatabase


def _fmt_compacto(v) -> str:
    """Formato compacto de montos para columnas estrechas: $31.4M / $850K."""
    v = float(v)  # DuckDB devuelve Decimal; Decimal/float no está permitido
    av = abs(v)
    if av >= 1e9:
        return f"${v/1e9:,.1f}B"
    if av >= 1e6:
        return f"${v/1e6:,.1f}M"
    if av >= 1e3:
        return f"${v/1e3:,.0f}K"
    return f"${v:,.0f}"


# ============================================================
# CSS — compresión de spacing en dashboard
# ============================================================
def _inject_css():
    """CSS que elimina el espacio excesivo entre elementos del kanban."""
    st.markdown(
        """
        <style>
        /* ===== Compresión global kanban ===== */

        /* CRITICO: Streamlit clava la altura del wrapper interno de cada markdown
           en la medida del primer render (p.ej. 11.6px) y no la actualiza cuando el
           contenido crece -> el contenido se desborda y choca con el elemento
           siguiente. Forzar altura auto en todo el dashboard. */
        [data-testid="stMarkdown"] > div {
            height: auto !important;
        }

        /* CRITICO 2: stMarkdownContainer trae margin-bottom: -16px (compensacion de
           parrafos de Streamlit). En los headers y cards del kanban ese margen
           negativo reduce la altura del contenedor por debajo del contenido real
           y los elementos colisionan entre si. Anularlo solo ahi. */
        [data-testid="stMarkdownContainer"]:has(> .kanban-hdr),
        [data-testid="stMarkdownContainer"]:has(> .kanban-card) {
            margin-bottom: 0 !important;
        }

        /* Columns dentro de columnas kanban - reducir gap */
        [data-testid="stColumn"] {
            gap: 2px !important;
            min-width: 0 !important;
        }

        /* Eliminar margenes extra de sub-columns */
        [data-testid="stColumn"] > div {
            gap: 2px !important;
        }

        /* Metricas colapsadas sin padding */
        .stMetric[data-testid="stMetric"] > div {
            background-color: transparent !important;
            border: none !important;
            padding: 1px 0 !important;
            min-height: auto !important;
        }

        /* Progress bar compacta */
        [data-testid="stProgress"] {
            margin: 2px 0 !important;
            padding: 0 !important;
        }
        [data-testid="stHorizontalBlock"] progress {
            height: 4px !important;
        }

        /* Botones compactos secundarios */
        .stButton > button[type="secondary"],
        [data-testid="stButton"] > button[type="secondary"] {
            background-color: rgba(255, 255, 255, 0.05) !important;
            color: #9ca3af !important;
            font-size: 0.6875rem !important;
            padding: 3px 8px !important;
            min-height: 26px !important;
            border-radius: 4px !important;
        }
        [data-testid="stButton"] > button[type="secondary"]:hover {
            background-color: rgba(255, 255, 255, 0.1) !important;
            color: #fff !important;
        }

        /* Separadores finos */
        hr {
            border-top: 1px solid rgba(255, 255, 255, 0.04) !important;
            margin: 6px 0 !important;
        }

        /* Expander compacto */
        [data-testid="stExpander"] > summary {
            font-size: 0.6875rem !important;
            color: #9ca3af !important;
            padding: 4px 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# Layout helper — reduce gap entre sub-columns
# ============================================================
def _ncols(n, *, gap="small"):
    """Columnas compactas con gap minimo."""
    return st.columns(n, gap="mini" if n <= 2 else gap)


# ============================================================
# Pipeline por etapas (Kanban)
# ============================================================
_ETAPAS = ["nuevo", "contactado", "reunion", "propuesta", "negociacion"]
_ETAPA_LABELS = {
    "nuevo": "Nuevo",
    "contactado": "Contactado",
    "reunion": "Reunion",
    "propuesta": "Propuesta",
    "negociacion": "Negociacion",
}
# NOTA: no usar sintaxis :material/xxx: dentro de HTML unsafe_allow_html —
# Streamlit no la convierte en icono, queda como texto crudo.


def _render_kanban_cards(pipeline):
    """Renderizar columnas Kanban con cards compactas HTML puro."""
    cols = st.columns(len(_ETAPAS))

    for i, etapa in enumerate(_ETAPAS):
        with cols[i]:
            label = _ETAPA_LABELS[etapa]
            opps_etapa = [o for o in pipeline if o.get("etapa") == etapa]

            # ── Encabezado columna inline (sin :material/: — no se renderiza en HTML) ──
            # Un solo div raíz con flex: label + ops a la izquierda, monto a la derecha.
            total_val = sum(o.get("valor_estimado", 0) for o in opps_etapa)
            val_str = _fmt_compacto(total_val) if total_val else "—"
            n = len(opps_etapa)
            header = (
                f'<div class="kanban-hdr" style="display:flex;align-items:baseline;justify-content:space-between;'
                f'gap:8px;font-size:0.75rem;line-height:1.3;padding-bottom:12px;">'
                f'<span style="font-weight:600;color:#e5e7eb;white-space:nowrap;">'
                f'{label} <span style="color:#6b7280;font-weight:500;">· {n} ops</span></span>'
                f'<span style="color:#9ca3af;white-space:nowrap;">{val_str}</span>'
                f'</div>'
            )
            st.markdown(header, unsafe_allow_html=True)

            st.divider()

            # ── Cards — un solo container, HTML directo ──
            for opp in opps_etapa:
                opp_id = opp.get("oportunidad_id", "")
                empresa = opp.get("empresa_nombre", "")
                valor = opp.get("valor_estimado", 0)
                prob = opp.get("probabilidad", 0)
                prioridad = opp.get("prioridad", "")

                prior_colors = {
                    "alta": "#f59e0b",
                    "media": "#60a5fa",
                    "baja": "#6b7280",
                }
                p_color = prior_colors.get(str(prioridad).lower(), "#6b7280")
                val_m = round(valor / 1_000_000, 1)

                # Card completa HTML plano — cero gaps de Streamlit
                card = (
                    '<div class="kanban-card" style="margin-bottom:3px;padding:6px 8px;'
                    'background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.04);'
                    'border-radius:5px;">'

                    # Row superior: nombre + badge + valor
                    f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:3px;">'
                    f'<span style="font-size:0.75rem;font-weight:600;color:#fff;">{empresa}</span>'
                    f'<div style="display:flex;align-items:center;gap:5px;">'
                    f'<div style="width:5px;height:5px;border-radius:50%;background:{p_color};"></div>'
                    f'<span style="font-size:0.625rem;color:#9ca3af;">${val_m:.1f}M</span>'
                    f'</div></div>'

                    # Barra de prob (progreso nativo pero compacto)
                    f'<div style="height:3px;border-radius:2px;background:rgba(255,255,255,0.08);margin-bottom:3px;">'
                    f'<div style="height:3px;border-radius:2px;background:#7cc016;width:{prob}%;"></div></div>'

                    # Fila de botones
                    f'<div style="display:flex;gap:3px;">'
                    f'<button data-testid="det_{opp_id}__btn'
                    f'"style="background:rgba(255,255,255,0.05);color:#9ca3af;border:1px solid rgba(255,255,255,0.06);'
                    f'padding:2px 6px;border-radius:3px;font-size:0.5625rem;cursor:pointer;">'
                    f'Detalle</button>'
                    f'<button data-testid="anal_{opp_id}__btn'
                    f'"style="background:rgba(255,255,255,0.05);color:#9ca3af;border:1px solid rgba(255,255,255,0.06);'
                    f'padding:2px 6px;border-radius:3px;font-size:0.5625rem;cursor:pointer;">'
                    f'Analizar</button>'
                    f'</div></div>'
                )
                st.markdown(card, unsafe_allow_html=True)

                # Toggle para detalle completo (solo visible si se clickeo)
                if st.session_state.get(f"_detail_{opp_id}", False):
                    st.divider()
                    _show_opportunity_detail(opp)


def _show_opportunity_detail(opp):
    """Detalles completos compactos."""
    c1, c2 = st.columns(2, gap="small")

    labels_l = [("Empresa", opp.get("empresa_nombre", "")),
                ("Industria", opp.get("industria", "")),
                ("Contacto", opp.get("contacto_nombre", ""))]
    labels_r = [("Valor", f"${opp.get('valor_estimado', 0):,.0f}" if opp.get('valor_estimado') else "—"),
                ("Probabilidad", f"{opp.get('probabilidad', 0)}%"),
                ("Etapa", opp.get("etapa", "").replace("_", " ").title()),
                ("Fecha cierre", opp.get("fecha_cierre_estimada", "N/A"))]

    with c1:
        for l, v in labels_l:
            st.caption(l)
            st.write(v)

    with c2:
        for l, v in labels_r:
            st.caption(l)
            st.write(v)


# ============================================================
# Top oportunidades
# ============================================================
def _render_top_opportunities(pipeline):
    top_opp = sorted(
        pipeline,
        key=lambda x: x.get("valor_estimado", 0) * x.get("probabilidad", 0) / 100,
        reverse=True,
    )[:10]

    if not top_opp:
        return

    st.divider()

    st.markdown(
        '<span style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;">Top oportunidades por valor ponderado</span>',
        unsafe_allow_html=True,
    )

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

    sel = st.selectbox(
        "Seleccionar oportunidad para analizar:",
        [f"#{o['oportunidad_id']} {o['empresa_nombre']}" for o in top_opp],
        key="top_op_selector",
        label_visibility="collapsed",
    )

    if sel and any(o["empresa_nombre"] in sel for o in top_opp):
        if st.button(":material/lightbulb: Generar insight automatico", use_container_width=True):
            st.session_state._analyzing = True
            for opp in top_opp:
                if opp["empresa_nombre"] in sel:
                    st.session_state._opp_to_analyze = opp
                    break


def render_dashboard_pipeline(db: CAVADatabase):
    """Dashboard completo de pipeline comercial."""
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

    # Metrics principales
    m_cols = st.columns(4)
    total_valor = sum(o.get("valor_estimado", 0) for o in pipeline)
    total_pond = sum(o.get("valor_estimado", 0) * o.get("probabilidad", 0) / 100 for o in pipeline)

    with m_cols[0]:
        st.metric("Activas", len(pipeline))
    with m_cols[1]:
        st.metric("Valor Total", f"${total_valor:,.0f}")
    with m_cols[2]:
        st.metric("Valor Ponderado", f"${total_pond:,.0f}")
    with m_cols[3]:
        try:
            ganadas = db.conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(valor_estimado), 0) FROM oportunidades WHERE etapa = 'cerrado_ganado'"
            ).fetchone()
            gv = ganadas[1] if ganadas and ganadas[1] else 0
            if ganadas[0]:
                # Monto en delta (linea secundaria) para que no trunque el valor principal
                st.metric("Ganadas", str(ganadas[0]), delta=f"${gv/1e6:,.1f}M cerrado", delta_color="off")
            else:
                st.metric("Ganadas", "0")
        except Exception:
            st.metric("Ganadas", "—")

    st.divider()

    # Kanban interactivo
    _render_kanban_cards(pipeline)

    # Top oportunidades
    _render_top_opportunities(pipeline)

    # Métricas comerciales y próximas acciones
    _render_metricas_comerciales(db, pipeline)
    _render_proximas_acciones(db, pipeline)


# ============================================================
# Métricas comerciales (negocio, no uso de agente)
# ============================================================
def _render_metricas_comerciales(db: CAVADatabase, pipeline: List[Dict]):
    """Renderizar métricas de negocio: tasa de conversion, valor por etapa, etc."""
    st.divider()
    st.markdown(
        '<span style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;">Metricas Comerciales</span>',
        unsafe_allow_html=True,
    )

    try:
        # Conversión por etapa
        etapas = db.conn.execute("""
            SELECT etapa, COUNT(*) as n, COALESCE(SUM(valor_estimado), 0) as valor_total
            FROM oportunidades
            GROUP BY etapa
            ORDER BY valor_total DESC
        """).fetchall()
        cols_etapa = [desc[0] for desc in db.conn.description]
        etapa_data = [dict(zip(cols_etapa, r)) for r in etapas]

        # Total ganadas y perdidas
        ganadas = db.conn.execute("""
            SELECT COUNT(*), COALESCE(SUM(valor_estimado), 0)
            FROM oportunidades WHERE etapa = 'cerrado_ganado'
        """).fetchone()
        perdidas = db.conn.execute("""
            SELECT COUNT(*), COALESCE(SUM(valor_estimado), 0)
            FROM oportunidades WHERE etapa = 'cerrado_perdido'
        """).fetchone()

        total_cerradas = (ganadas[0] or 0) + (perdidas[0] or 0)
        tasa_conversion = (ganadas[0] / total_cerradas * 100) if total_cerradas > 0 else 0

        m_cols = st.columns(4)
        with m_cols[0]:
            st.metric("Tasa Conversion", f"{tasa_conversion:.1f}%")
        with m_cols[1]:
            st.metric("Valor Ganadas", f"${ganadas[1] or 0:,.0f}")
        with m_cols[2]:
            st.metric("Valor Perdidas", f"${perdidas[1] or 0:,.0f}")
        with m_cols[3]:
            st.metric("Etapas Activas", len([e for e in etapa_data if e["etapa"] not in ("cerrado_ganado", "cerrado_perdido")]))

        st.divider()

        # Tabla de valor por etapa
        if etapa_data:
            st.markdown(
                '<span style="font-size:0.75rem;font-weight:600;color:#9ca3af;">'
                'Valor por Etapa</span>',
                unsafe_allow_html=True,
            )
            tabla_etapa = []
            for e in etapa_data:
                etapa_label = e["etapa"].replace("_", " ").title() if e["etapa"] else "Sin etapa"
                tabla_etapa.append({
                    "Etapa": etapa_label,
                    "Opps": e["n"],
                    "Valor Total": f"${e['valor_total'] or 0:,.0f}",
                })
            st.dataframe(tabla_etapa, hide_index=True, use_container_width=True)

    except Exception as e:
        st.error(f"Error cargando metricas comerciales: {e}")


# ============================================================
# Proximas acciones (oportunidades estancadas y cierres proximos)
# ============================================================
def _render_proximas_acciones(db: CAVADatabase, pipeline: List[Dict]):
    """Renderizar oportunidades estancadas y proximos cierres."""
    st.divider()
    st.markdown(
        '<span style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;">Proximas Acciones</span>',
        unsafe_allow_html=True,
    )

    try:
        # Oportunidades sin actividad reciente (estancadas > 14 dias)
        estancadas = db.conn.execute("""
            SELECT o.id, o.nombre, e.nombre as empresa_nombre, o.etapa, o.valor_estimado,
                   o.fecha_actualizacion, c.nombre as contacto_nombre
            FROM oportunidades o
            JOIN empresas e ON o.empresa_id = e.id
            LEFT JOIN contactos c ON o.contacto_id = c.id
            WHERE o.etapa NOT IN ('cerrado_ganado', 'cerrado_perdido')
            AND o.fecha_actualizacion <= CURRENT_TIMESTAMP - INTERVAL '14 days'
            ORDER BY o.fecha_actualizacion ASC
            LIMIT 10
        """).fetchall()
        cols_estancadas = [desc[0] for desc in db.conn.description]
        estancadas_data = [dict(zip(cols_estancadas, r)) for r in estancadas]

        # Oportunaciones con cierre proximo (<= 30 dias)
        cierres_proximos = db.conn.execute("""
            SELECT o.id, o.nombre, e.nombre as empresa_nombre, o.etapa, o.valor_estimado,
                   o.fecha_cierre_estimada, o.probabilidad, c.nombre as contacto_nombre
            FROM oportunidades o
            JOIN empresas e ON o.empresa_id = e.id
            LEFT JOIN contactos c ON o.contacto_id = c.id
            WHERE o.etapa NOT IN ('cerrado_ganado', 'cerrado_perdido')
            AND o.fecha_cierre_estimada IS NOT NULL
            AND o.fecha_cierre_estimada <= CURRENT_DATE + INTERVAL '30 days'
            ORDER BY o.fecha_cierre_estimada ASC
            LIMIT 10
        """).fetchall()
        cols_cierres = [desc[0] for desc in db.conn.description]
        cierres_data = [dict(zip(cols_cierres, r)) for r in cierres_proximos]

        col_a, col_b = st.columns(2, gap="small")

        with col_a:
            st.markdown(
                '<span style="font-size:0.6875rem;color:#ef4444;">'
                'Estancadas (>14 dias sin movimiento)</span>',
                unsafe_allow_html=True,
            )
            if estancadas_data:
                tabla_estancadas = []
                for e in estancadas_data:
                    tabla_estancadas.append({
                        "Opp": f"#{e['id']}",
                        "Empresa": e["empresa_nombre"],
                        "Etapa": e["etapa"].replace("_", " ").title() if e["etapa"] else "—",
                        "Valor": f"${float(e['valor_estimado'] or 0):,.0f}",
                        "Ultima Actividad": str(e["fecha_actualizacion"])[:10] if e["fecha_actualizacion"] else "—",
                    })
                st.dataframe(tabla_estancadas, hide_index=True, use_container_width=True)
            else:
                st.caption("Sin oportunidades estancadas.")

        with col_b:
            st.markdown(
                '<span style="font-size:0.6875rem;color:#7cc016;">'
                'Cierres Proximos (<=30 dias)</span>',
                unsafe_allow_html=True,
            )
            if cierres_data:
                tabla_cierres = []
                for c in cierres_data:
                    tabla_cierres.append({
                        "Opp": f"#{c['id']}",
                        "Empresa": c["empresa_nombre"],
                        "Etapa": c["etapa"].replace("_", " ").title() if c["etapa"] else "—",
                        "Valor": f"${float(c['valor_estimado'] or 0):,.0f}",
                        "Prob": f"{c['probabilidad'] or 0}%",
                        "Cierre Estimado": str(c["fecha_cierre_estimada"])[:10] if c["fecha_cierre_estimada"] else "—",
                    })
                st.dataframe(tabla_cierres, hide_index=True, use_container_width=True)
            else:
                st.caption("Sin cierres proximos.")

    except Exception as e:
        st.error(f"Error cargando proximas acciones: {e}")

    # --- Panel de Observabilidad (logs de traza) ---
    st.divider()
    _render_logs_observabilidad()


def _render_logs_observabilidad():
    """Panel de observabilidad: muestra los últimos eventos de traza desde logs/agente.log."""
    import os
    import json

    st.markdown(
        '<span style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;">Observabilidad — Traces de Ejecución</span>',
        unsafe_allow_html=True,
    )
    log_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs", "agente.log"
    )

    if not os.path.exists(log_path):
        st.caption("Sin registros de observabilidad aún.")
        return

    try:
        with open(log_path, "r", encoding="utf-8") as f:
            lineas = f.readlines()
    except Exception as e:
        st.error(f"Error leyendo logs: {e}")
        return

    # Filtrar solo líneas con trace_id (eventos de observabilidad)
    eventos = []
    for l in reversed(lineas):
        l = l.strip()
        if l and '"trace_id"' in l and '"span_id"' in l and '"openinference"' in l:
            try:
                eventos.append(json.loads(l))
            except Exception:
                continue
        if len(eventos) >= 20:
            break

    if not eventos:
        st.caption("Sin eventos de observabilidad capturados.")
        return

    # Mostrar resumen de métricas
    col1, col2, col3 = st.columns(3)
    total_traces = len(set(e.get("trace_id", "") for e in eventos))
    errores = sum(1 for e in eventos if not e.get("exito", True))
    latencia_prom = round(
        sum(e.get("duracion_ms", 0) for e in eventos) / len(eventos), 1
    ) if eventos else 0
    with col1:
        st.metric("Traces", total_traces)
    with col2:
        st.metric("Errores", errores)
    with col3:
        st.metric("Latencia prom.", f"{latencia_prom} ms")

    st.caption(f"Últimos {len(eventos)} eventos (más recientes primero).")

    # Mostrar tabla simplificada
    filas = []
    for ev in eventos:
        filas.append({
            "Hora": ev.get("timestamp", "")[:19].replace("T", " "),
            "Tipo": ev.get("openinference.span.kind", "?"),
            "Nombre": ev.get("nombre", ""),
            "Duración (ms)": ev.get("duracion_ms", 0),
            "Trace ID": ev.get("trace_id", ""),
            "Span ID": ev.get("span_id", ""),
            "Éxito": "✅" if ev.get("exito", True) else "❌",
        })
    st.dataframe(filas, hide_index=True, use_container_width=True)

