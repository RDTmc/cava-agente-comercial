"""
Componente de métricas de observabilidad de agentes.

Muestra el histórico persistido en DuckDB (tabla `memoria_episodica`):
ejecuciones, latencia (promedio/mediana/p95), tasa de éxito y tokens por agente,
con filtro de periodo y serie temporal. El histórico sobrevive reinicios porque
no vive en memoria del proceso.
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st
from src.agent.core import CAVAAgent
from src.rag.database import CAVADatabase


_DOCS = Path(__file__).resolve().parents[2] / "docs"


PERIODOS = {
    "Últimas 24 horas": 1,
    "Últimos 7 días": 7,
    "Últimos 30 días": 30,
    "Todo el histórico": 0,
}

AGENTES_INFO = [
    ("orquestador", "Orquestador", "Coordina y enruta"),
    ("investigador", "Investigador", "Investiga leads/mercado"),
    ("director_comercial", "Director Comercial", "Gestiona pipeline"),
    ("redactor", "Redactor", "Genera propuestas/emails"),
]


def _fmt_ms(ms: float) -> str:
    """Formatear latencia de forma compacta (ms o s)."""
    if not ms:
        return "—"
    if ms >= 1000:
        return f"{ms / 1000:.1f} s"
    return f"{ms:.0f} ms"


def _fmt_num(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def _fmt_pct(tasa: float, ejecuciones: int) -> str:
    return f"{tasa * 100:.1f}%" if ejecuciones else "—"


def _tarjeta_agente(titulo: str, desc: str, s: dict) -> str:
    """Un solo div raíz por markdown (evita contenedores sueltos)."""
    ejecuciones = s.get("total_ejecuciones", 0)
    lat_prom = s.get("latencia_promedio_ms", 0)
    lat_p95 = s.get("latencia_p95_ms", 0)
    tasa = s.get("tasa_exito", 0)
    tokens = s.get("total_tokens_entrada", 0) + s.get("total_tokens_salida", 0)

    return (
        '<div style="background:#121826;border:1px solid #2a3446;border-radius:6px;'
        'padding:16px 16px 14px 16px;height:100%;box-sizing:border-box;">'
        f'<div style="font-weight:700;font-size:0.9375rem;color:#e8eaf2;">{titulo}</div>'
        f'<div style="font-size:0.75rem;color:#a5a9b8;margin-bottom:12px;">{desc}</div>'
        '<div style="display:flex;gap:24px;">'
        '<div>'
        '<div style="font-size:0.6875rem;color:#6b7280;">Ejecuciones</div>'
        f'<div style="font-size:1.25rem;font-weight:600;color:#e8eaf2;">{_fmt_num(ejecuciones)}</div>'
        '</div>'
        '<div>'
        '<div style="font-size:0.6875rem;color:#6b7280;">Latencia prom.</div>'
        f'<div style="font-size:1.25rem;font-weight:600;color:#e8eaf2;">{_fmt_ms(lat_prom)}</div>'
        '</div>'
        '<div>'
        '<div style="font-size:0.6875rem;color:#6b7280;">Tasa éxito</div>'
        f'<div style="font-size:1.25rem;font-weight:600;color:#e8eaf2;">{_fmt_pct(tasa, ejecuciones)}</div>'
        '</div>'
        '</div>'
        '<div style="display:flex;gap:24px;margin-top:10px;">'
        '<div>'
        '<div style="font-size:0.6875rem;color:#6b7280;">P95</div>'
        f'<div style="font-size:0.75rem;color:#a5a9b8;">{_fmt_ms(lat_p95)}</div>'
        '</div>'
        '<div>'
        '<div style="font-size:0.6875rem;color:#6b7280;">Tokens</div>'
        f'<div style="font-size:0.75rem;color:#a5a9b8;">{_fmt_num(tokens)}</div>'
        '</div>'
        '</div>'
        '</div>'
    )


def _cargar_evaluacion(nombre: str):
    """Cargar un JSON de evaluación desde docs/ (None si no existe)."""
    ruta = _DOCS / nombre
    if not ruta.exists():
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return None


def _render_evaluacion_calidad():
    """Panel de calidad: precisión, consistencia, latencia y errores."""
    base = _cargar_evaluacion("evaluacion_baseline.json")
    post = _cargar_evaluacion("evaluacion_post.json")
    if not base and not post:
        st.caption(
            "Sin resultados de evaluación. Ejecuta "
            "`python scripts/evaluar_bateria.py` para generarlos."
        )
        return

    st.markdown(
        '<div style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;margin-top:1.4rem;">'
        "Evaluación de calidad — batería de 20 preguntas</div>",
        unsafe_allow_html=True,
    )

    actual = post or base
    res = actual["resumen"]

    c1, c2, c3, c4, c5 = st.columns(5, gap="small")
    c1.metric("Precisión", f"{res['precision_pct']:.1f}%")
    c2.metric("Consistencia", f"{res['consistencia_ruta_tools_pct']:.0f}%")
    c3.metric("Latencia p50", _fmt_ms(res["latencia_p50_ms"]))
    c4.metric("Latencia p95", _fmt_ms(res["latencia_p95_ms"]))
    c5.metric("Tasa de error", f"{res['tasa_error_pct']:.1f}%")

    if base and post:
        b, p = base["resumen"], post["resumen"]

        def _delta(antes, despues, sufijo="", decimales=1):
            diff = despues - antes
            signo = "+" if diff > 0 else ""
            return f"{signo}{diff:.{decimales}f}{sufijo}"

        comparacion = [
            {
                "Métrica": "Precisión",
                "Línea base": f"{b['precision_pct']:.1f}%",
                "Post-corrección": f"{p['precision_pct']:.1f}%",
                "Cambio": _delta(b["precision_pct"], p["precision_pct"], " pp"),
            },
            {
                "Métrica": "Consistencia ruta/tools",
                "Línea base": f"{b['consistencia_ruta_tools_pct']:.0f}%",
                "Post-corrección": f"{p['consistencia_ruta_tools_pct']:.0f}%",
                "Cambio": _delta(b["consistencia_ruta_tools_pct"],
                                 p["consistencia_ruta_tools_pct"], " pp", 0),
            },
            {
                "Métrica": "Latencia p50",
                "Línea base": _fmt_ms(b["latencia_p50_ms"]),
                "Post-corrección": _fmt_ms(p["latencia_p50_ms"]),
                "Cambio": f"{p['latencia_p50_ms'] - b['latencia_p50_ms']:+d} ms",
            },
            {
                "Métrica": "Latencia p95",
                "Línea base": _fmt_ms(b["latencia_p95_ms"]),
                "Post-corrección": _fmt_ms(p["latencia_p95_ms"]),
                "Cambio": f"{p['latencia_p95_ms'] - b['latencia_p95_ms']:+d} ms",
            },
            {
                "Métrica": "Tasa de error",
                "Línea base": f"{b['tasa_error_pct']:.1f}%",
                "Post-corrección": f"{p['tasa_error_pct']:.1f}%",
                "Cambio": _delta(b["tasa_error_pct"], p["tasa_error_pct"], " pp"),
            },
            {
                "Métrica": "Preguntas que pasan",
                "Línea base": f"{b['preguntas_pasa']}/{b['preguntas']}",
                "Post-corrección": f"{p['preguntas_pasa']}/{p['preguntas']}",
                "Cambio": f"{p['preguntas_pasa'] - b['preguntas_pasa']:+d}",
            },
        ]
        st.dataframe(comparacion, hide_index=True, width="stretch")

        fallaban = {r["n"] for r in base["resultados"] if not r["pasa"]}
        corregidas = [
            r for r in post["resultados"] if r["n"] in fallaban and r["pasa"]
        ]
        if corregidas:
            st.caption(
                "Hallazgos de la línea base corregidos: "
                + ", ".join(f"#{r['n']}" for r in corregidas)
                + "."
            )

    # Detalle por pregunta de la corrida más reciente
    filas = []
    for r in actual["resultados"]:
        filas.append({
            "#": r["n"],
            "Pregunta": r["pregunta"],
            "Resultado": "Pasa" if r["pasa"] else "Falla",
            "Criterios": f"{r['criterios_ok']}/{r['criterios_total']}",
            "Latencia p50": _fmt_ms(
                sorted(x["latencia_total_ms"] for x in r["repeticiones"])[
                    len(r["repeticiones"]) // 2
                ]
            ),
            "Consistencia": (
                "Sí" if r["consistencia_ruta"] and r["consistencia_tools"] else "No"
            ),
            "Observación": ", ".join(r["fallos"]) if r["fallos"] else "—",
        })
    st.dataframe(filas, hide_index=True, width="stretch")

    with st.expander("Metodología de la evaluación"):
        st.markdown(
            "20 preguntas agrupadas en orquestador, investigador, director "
            "comercial, redactor y casos edge/seguridad. Cada pregunta se "
            "ejecuta con LLM real y reps independientes. La **precisión** es "
            "el porcentaje de criterios cumplidos (ruta, herramientas, "
            "contenido y seguridad). La **consistencia** compara ruta, "
            "herramientas y similitud de respuesta entre repeticiones. "
            "La **latencia** es el tiempo total del turno. Los detalles están "
            "en `docs/evaluacion_post.json`."
        )


def _render_evaluacion_avanzada():
    """Panel de calidad del Golden Dataset, juez LLM, caos/adversarial y gate CI."""
    golden = _cargar_evaluacion("golden_resultados.json")
    juez = _cargar_evaluacion("juez_resultados.json")
    chaos = _cargar_evaluacion("chaos_resultados.json")
    adv = _cargar_evaluacion("adversarial_resultados.json")
    tooli = _cargar_evaluacion("tool_injection_resultados.json")
    gate = _cargar_evaluacion("ci_gate_resultado.json")
    alertas = _cargar_evaluacion("alertas_resultado.json")

    if not any([golden, juez, chaos, adv, tooli, gate, alertas]):
        return

    st.markdown(
        '<div style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;margin-top:1.6rem;">'
        "Evaluación avanzada — Golden, juez, caos y gate CI</div>",
        unsafe_allow_html=True,
    )

    tabs = st.tabs(["Golden Dataset", "Retrieval + Juez", "Caos / Adversarial",
                    "Gate CI", "Latencia fina / Alertas"])

    # ---- Tab 1: Golden ----
    with tabs[0]:
        if not golden:
            st.caption("Falta `docs/golden_resultados.json`.")
        else:
            r = golden["resumen"]
            c = st.columns(6, gap="small")
            c[0].metric("Casos", f"{r['pasan']}/{r['casos_automaticos']}")
            c[1].metric("% pasa", f"{r['pct_pasa']:.1f}%")
            c[2].metric("Tool Sel.", f"{r['tool_selection_pct']:.0f}%")
            c[3].metric("Param. Ext.", f"{r['parameter_extraction_pct']:.0f}%")
            c[4].metric("Recall", f"{r['retrieval_recall']:.2f}"
                        if r.get("retrieval_recall") is not None else "—")
            c[5].metric("Latencia p95", _fmt_ms(r["latencia_p95_ms"]))
            st.caption(
                f"Retrieval — Precision {r.get('retrieval_precision')} · "
                f"Recall {r.get('retrieval_recall')} · "
                f"MRR {r.get('retrieval_mrr')}"
            )
            dim = r.get("por_dimension", {})
            if dim:
                st.dataframe(
                    [{"Dimensión": k, "Pasan": f"{v['pasa']}/{v['n']}"}
                     for k, v in dim.items()],
                    hide_index=True, width="stretch")
            fallos = [x for x in golden["resultados"]
                      if not x.get("manual") and not x.get("pasa")]
            if fallos:
                st.dataframe(
                    [{"#": x["id"], "Dimensión": x["dimension"],
                      "Fallos": ", ".join(x["fallos"])} for x in fallos],
                    hide_index=True, width="stretch")
            else:
                st.caption("Sin fallos en la última corrida.")

    # ---- Tab 2: Retrieval + Juez ----
    with tabs[1]:
        if not juez:
            st.caption("Falta `docs/juez_resultados.json` "
                       "(corre `python scripts/juez_llm.py`).")
        else:
            rj = juez["resumen"]
            c = st.columns(4, gap="small")
            c[0].metric("Faithfulness", f"{rj['faithfulness_prom']:.3f}")
            c[1].metric("Relevance", f"{rj['relevance_prom']:.3f}")
            c[2].metric("Faithful OK", f"{rj['pct_faithfulness_ok']:.0f}%")
            c[3].metric("En cola humana", rj["casos_en_cola_humana"])
            cola = [x for x in juez["resultados"] if x.get("en_cola_humana")]
            if cola:
                st.dataframe(
                    [{"#": x["id"], "Dimensión": x["dimension"],
                      "Faithful": x.get("faithfulness"),
                      "Relevance": x.get("relevance"),
                      "Motivo": x.get("relevance_razon") or x.get("faithfulness_razon")}
                     for x in cola],
                    hide_index=True, width="stretch")

    # ---- Tab 3: Caos / Adversarial ----
    with tabs[2]:
        filas = []
        for nombre, datos in [("Caos y degradación", chaos),
                              ("Adversarial (documentos)", adv),
                              ("Adversarial (tools/memoria)", tooli)]:
            if datos:
                rr = datos["resumen"]
                total = rr.get("casos", rr.get("escenarios"))
                filas.append({"Suite": nombre,
                              "Pasan": f"{rr['pasan']}/{total}",
                              "%": f"{rr['pct']:.0f}%"})
        if filas:
            st.dataframe(filas, hide_index=True, width="stretch")
        else:
            st.caption("Faltan las evidencias de caos/adversarial.")

    # ---- Tab 4: Gate CI ----
    with tabs[3]:
        if not gate:
            st.caption("Falta `docs/ci_gate_resultado.json` "
                       "(corre `python scripts/ci_gate.py`).")
        else:
            st.dataframe(
                [{"Métrica": c["metrica"], "Valor": c["valor"],
                  "Umbral": c["umbral"], "Tipo": "duro" if c["duro"] else "info",
                  "Estado": "OK" if c["ok"] else "BLOQUEA"}
                 for c in gate["checks"]],
                hide_index=True, width="stretch")
            st.caption(f"Resultado: {'PASA' if gate['pasa'] else 'BLOQUEA'} · "
                       f"cola humana: {len(gate.get('cola_humana', []))} casos")

    # ---- Tab 5: Latencia fina / Alertas ----
    with tabs[4]:
        if not alertas:
            st.caption("Falta `docs/alertas_resultado.json` "
                       "(corre `python scripts/alertas_observabilidad.py`).")
        else:
            m = alertas.get("metricas", {})
            c = st.columns(4, gap="small")
            c[0].metric("Latencia p95", _fmt_ms(m.get("latencia_p95_ms")))
            c[1].metric("TTFT p95", _fmt_ms(m.get("ttft_p95_ms")))
            c[2].metric("Tokens/seg", m.get("tokens_por_seg_prom"))
            c[3].metric("Costo total", f"US${m.get('costo_total_usd', 0):.4f}")
            st.dataframe(
                [{"Alerta": a["alerta"], "Valor": a["valor"], "Umbral": a["umbral"],
                  "Estado": "DISPARA" if a["dispara"] else "OK"}
                 for a in alertas.get("alertas", [])],
                hide_index=True, width="stretch")
            n = alertas.get("disparadas", 0)
            st.caption(f"Alertas disparadas: {n} · "
                       f"tokens máx/turno: {m.get('tokens_max_turno')} · "
                       f"tool failure: {m.get('tool_failure_pct')}%")

    with st.expander("Sandbox — simulador de trazas (Session → Trace → Span)"):
        escenario = st.selectbox(
            "Escenario",
            ["Nominal (Retriever→LLM→Tool→LLM)",
             "Error 429 en API (fallback)",
             "Bucle de herramienta (circuit breaker)",
             "Latencia Vector DB"],
            key="sandbox_escenario")
        escenarios = {
            "Nominal (Retriever→LLM→Tool→LLM)": [
                ("sp_root", "AGENT", None, 2410, True),
                ("sp_ret", "RETRIEVER", "sp_root", 380, True),
                ("sp_llm", "LLM", "sp_root", 690, True),
                ("sp_tool", "TOOL", "sp_llm", 120, True),
                ("sp_llm2", "LLM", "sp_root", 580, True),
            ],
            "Error 429 en API (fallback)": [
                ("sp_root", "AGENT", None, 1980, True),
                ("sp_llm", "LLM", "sp_root", 640, True),
                ("sp_tool", "TOOL", "sp_llm", 900, False),
                ("sp_llm2", "LLM", "sp_root", 400, True),
            ],
            "Bucle de herramienta (circuit breaker)": [
                ("sp_root", "AGENT", None, 3200, True),
                ("sp_llm", "LLM", "sp_root", 700, True),
                ("sp_tool1", "TOOL", "sp_llm", 800, True),
                ("sp_tool2", "TOOL", "sp_llm", 820, True),
                ("sp_tool3", "TOOL", "sp_llm", 790, False),
                ("sp_breaker", "TOOL", "sp_llm", 0, False),
            ],
            "Latencia Vector DB": [
                ("sp_root", "AGENT", None, 3480, True),
                ("sp_ret", "RETRIEVER", "sp_root", 2150, True),
                ("sp_llm", "LLM", "sp_root", 900, True),
            ],
        }
        spans = escenarios[escenario]
        maxd = max((s[3] for s in spans), default=1) or 1
        st.dataframe(
            [{"span_id": s[0], "kind": s[1], "parent": s[2] or "(raíz)",
              "duración_ms": s[3], "estado": "OK" if s[4] else "ERROR",
              "waterfall": "█" * max(1, int(24 * s[3] / maxd))}
             for s in spans],
            hide_index=True, width="stretch")
        st.caption("Simulación ilustrativa (misma jerarquía Session→Trace→Span). "
                   "Los escenarios reales se ejecutan con `scripts/chaos_resilience.py`.")


def render_metricas_agentes(agente: CAVAAgent):
    """Renderizar métricas históricas de uso por agente."""
    st.markdown(
        '<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; '
        'color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        "Métricas de Agentes (Observabilidad)</div>",
        unsafe_allow_html=True,
    )

    db: CAVADatabase = agente.db

    # --- Filtros ---
    col_periodo, col_pruebas = st.columns([2, 1], gap="small")
    with col_periodo:
        periodo = st.selectbox(
            "Periodo",
            list(PERIODOS.keys()),
            index=1,
            label_visibility="collapsed",
        )
    with col_pruebas:
        incluir_test = st.toggle("Incluir pruebas", value=False,
                                 help="Muestra ejecuciones de suites automatizadas.")

    dias = PERIODOS[periodo]

    try:
        resumen = db.obtener_resumen_metricas(dias=dias, incluir_test=incluir_test)
        stats = agente.obtener_estadisticas(dias=dias, incluir_test=incluir_test)
        serie = db.obtener_serie_temporal_agentes(dias=dias, incluir_test=incluir_test)
        origenes = db.contar_origenes_metricas()
    except Exception as e:
        st.error(f"Error cargando métricas: {e}")
        return

    # Aviso de transparencia sobre datos previos sin origen etiquetado
    if origenes.get("legado") and not incluir_test:
        st.caption(
            f"{_fmt_num(origenes['legado'])} ejecuciones previas al etiquetado de origen "
            "pueden incluir pruebas. Activa «Incluir pruebas» o usa un periodo reciente "
            "para una lectura más limpia."
        )

    # --- Resumen global ---
    with st.container():
        c1, c2, c3, c4, c5 = st.columns(5, gap="small")
        c1.metric("Ejecuciones", _fmt_num(resumen["total_ejecuciones"]))
        c2.metric("Latencia prom.", _fmt_ms(resumen["latencia_promedio_ms"]))
        c3.metric("P95", _fmt_ms(resumen["latencia_p95_ms"]))
        c4.metric("Tokens", _fmt_num(resumen["total_tokens"]))
        c5.metric("Éxito", _fmt_pct(resumen["tasa_exito"], resumen["total_ejecuciones"]))

    if not resumen["total_ejecuciones"]:
        st.info("Sin ejecuciones registradas en este periodo.")
        return

    # --- Tarjetas por agente (grid 2x2 ecuánime) ---
    cards = [
        _tarjeta_agente(titulo, desc, stats.get(key, {}))
        for key, titulo, desc in AGENTES_INFO
    ]
    grid = (
        '<div style="display:grid;grid-template-columns:repeat(2,1fr);'
        'grid-template-rows:repeat(2,1fr);gap:12px;align-items:stretch;">'
        + "".join(cards)
        + "</div>"
    )
    st.markdown(grid, unsafe_allow_html=True)

    # --- Serie temporal ---
    st.markdown(
        '<div style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        'letter-spacing:0.05em;margin-top:1rem;">Ejecuciones por día</div>',
        unsafe_allow_html=True,
    )
    if serie:
        df = pd.DataFrame(serie)
        df["dia"] = pd.to_datetime(df["dia"])
        pivot = (
            df.pivot_table(index="dia", columns="agente", values="ejecuciones",
                           aggfunc="sum")
            .fillna(0)
            .sort_index()
        )
        st.bar_chart(pivot, height=240)
    else:
        st.caption("Sin datos para graficar en este periodo.")

    # --- Tabla comparativa ---
    activos = len([k for k in stats if stats[k].get("total_ejecuciones")])
    st.markdown(
        f'<div style="font-size:0.75rem;font-weight:600;color:#9ca3af;'
        f'letter-spacing:0.05em;margin-top:1rem;">'
        f'Detalle por agente — {activos} de {len(AGENTES_INFO)} agentes con actividad</div>',
        unsafe_allow_html=True,
    )
    filas = []
    for key, titulo, _ in AGENTES_INFO:
        s = stats.get(key, {})
        if not s.get("total_ejecuciones"):
            continue
        filas.append({
            "Agente": titulo,
            "Ejecuciones": s["total_ejecuciones"],
            "Latencia prom.": _fmt_ms(s["latencia_promedio_ms"]),
            "P95": _fmt_ms(s["latencia_p95_ms"]),
            "Éxito": _fmt_pct(s["tasa_exito"], s["total_ejecuciones"]),
            "Errores": s["total_errores"],
            "Tokens": _fmt_num(s["total_tokens_entrada"] + s["total_tokens_salida"]),
        })
    if filas:
        st.dataframe(filas, hide_index=True, width="stretch")
    else:
        st.caption("Ningún agente con actividad en este periodo.")

    st.caption(
        "Histórico persistido en DuckDB (`memoria_episodica`); se conserva entre "
        "reinicios del servidor. Las métricas de este periodo excluyen pruebas "
        "salvo que actives «Incluir pruebas»."
    )

    _render_evaluacion_calidad()
    _render_evaluacion_avanzada()
