"""Genera las figuras del informe EP3 a partir de las evidencias JSON.

Salidas: <carpeta externa>/informes_ep3/figuras/*.png (fuera del repo público)

Uso:
    python scripts/generar_figuras.py
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
# Los informes académicos no se publican: las figuras se generan fuera del repo.
SALIDA = RAIZ.parent / "informes_ep3" / "figuras"
SALIDA.mkdir(parents=True, exist_ok=True)

AZUL = "#2563eb"
VERDE = "#16a34a"
NARANJA = "#ea580c"
GRIS = "#6b7280"
ROJO = "#dc2626"


def _cargar(nombre):
    ruta = DOCS / nombre
    if not ruta.exists():
        print(f"  (falta {nombre})")
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def fig_bateria():
    base = _cargar("evaluacion_baseline.json")
    post = _cargar("evaluacion_post.json")
    if not base or not post:
        return
    b, p = base["resumen"], post["resumen"]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))

    etiquetas = ["Precisión %", "Consistencia %", "Error %"]
    antes = [b["precision_pct"], b["consistencia_ruta_tools_pct"], b["tasa_error_pct"]]
    despues = [p["precision_pct"], p["consistencia_ruta_tools_pct"], p["tasa_error_pct"]]
    x = range(len(etiquetas))
    ax[0].bar([i - 0.2 for i in x], antes, 0.4, label="Línea base", color=GRIS)
    ax[0].bar([i + 0.2 for i in x], despues, 0.4, label="Post-corrección", color=AZUL)
    ax[0].set_xticks(list(x))
    ax[0].set_xticklabels(etiquetas)
    ax[0].set_ylim(0, 110)
    ax[0].set_title("Batería de 20 preguntas — calidad")
    ax[0].legend(fontsize=8)
    ax[0].grid(axis="y", alpha=0.3)

    ax[1].bar([0 - 0.2, 1 - 0.2], [b["latencia_p50_ms"], b["latencia_p95_ms"]],
              0.4, label="Línea base", color=GRIS)
    ax[1].bar([0 + 0.2, 1 + 0.2], [p["latencia_p50_ms"], p["latencia_p95_ms"]],
              0.4, label="Post-corrección", color=VERDE)
    ax[1].set_xticks([0, 1])
    ax[1].set_xticklabels(["Latencia p50", "Latencia p95"])
    ax[1].set_ylabel("ms")
    ax[1].set_title("Latencia del turno")
    ax[1].legend(fontsize=8)
    ax[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(SALIDA / "fig1_bateria.png", dpi=140)
    plt.close(fig)
    print("  fig1_bateria.png")


def fig_observabilidad():
    obs = _cargar("observabilidad_post.json")
    if not obs:
        return
    por = obs.get("por_kind", {})
    orden = [k for k in ["AGENT", "LLM", "TOOL", "RETRIEVER"] if k in por]
    if not orden:
        return
    fig, ax = plt.subplots(figsize=(6, 3.2))
    x = range(len(orden))
    ax.bar([i - 0.2 for i in x], [por[k]["p50_ms"] for k in orden], 0.4,
           label="p50", color=AZUL)
    ax.bar([i + 0.2 for i in x], [por[k]["p95_ms"] for k in orden], 0.4,
           label="p95", color=NARANJA)
    ax.set_xticks(list(x))
    ax.set_xticklabels(orden)
    ax.set_ylabel("ms (escala log)")
    ax.set_yscale("log")
    ax.set_title("Latencia por tipo de span (60 traces)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(SALIDA / "fig2_observabilidad.png", dpi=140)
    plt.close(fig)
    print("  fig2_observabilidad.png")


def fig_golden():
    g = _cargar("golden_resultados.json")
    if not g:
        return
    r = g["resumen"]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))

    dim = r.get("por_dimension", {})
    nombres = list(dim.keys())
    pct = [100 * dim[k]["pasa"] / dim[k]["n"] for k in nombres]
    ax[0].bar(nombres, pct, color=AZUL)
    ax[0].set_ylim(0, 110)
    ax[0].set_ylabel("% que pasa")
    ax[0].set_title(f"Golden Dataset — {r['pasan']}/{r['casos_automaticos']} "
                    f"({r['pct_pasa']:.1f} %)"
                    )
    ax[0].tick_params(axis="x", rotation=20)
    ax[0].grid(axis="y", alpha=0.3)

    et = ["Precision", "Recall", "MRR", "Tool Sel.", "Param. Ext."]
    vals = [100 * (r.get("retrieval_precision") or 0),
            100 * (r.get("retrieval_recall") or 0),
            100 * (r.get("retrieval_mrr") or 0),
            r.get("tool_selection_pct") or 0,
            r.get("parameter_extraction_pct") or 0]
    ax[1].bar(et, vals, color=[GRIS, VERDE, VERDE, AZUL, AZUL])
    ax[1].set_ylim(0, 110)
    ax[1].set_ylabel("%")
    ax[1].set_title("Retrieval y comportamiento agéntico")
    ax[1].tick_params(axis="x", rotation=20)
    ax[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(SALIDA / "fig3_golden.png", dpi=140)
    plt.close(fig)
    print("  fig3_golden.png")


def fig_juez_suites():
    juez = _cargar("juez_resultados.json")
    suites = [
        ("Caos", _cargar("chaos_resultados.json")),
        ("Adversarial", _cargar("adversarial_resultados.json")),
        ("Tools/memoria", _cargar("tool_injection_resultados.json")),
        ("Multi-turno", _cargar("multiturn_resultados.json")),
    ]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))

    if juez:
        rj = juez["resumen"]
        et = ["Faithfulness", "Relevance", "Faithful OK%", "Relevance OK%"]
        vals = [100 * rj["faithfulness_prom"], 100 * rj["relevance_prom"],
                rj["pct_faithfulness_ok"], rj["pct_relevance_ok"]]
        ax[0].bar(et, vals, color=[AZUL, VERDE, GRIS, GRIS])
        ax[0].axhline(85, color=ROJO, ls="--", lw=1, label="umbral 0.85")
        ax[0].set_ylim(0, 110)
        ax[0].set_ylabel("%")
        ax[0].set_title("Juez LLM (RAG Triad)")
        ax[0].tick_params(axis="x", rotation=20)
        ax[0].legend(fontsize=8)
        ax[0].grid(axis="y", alpha=0.3)

    nombres, valores = [], []
    for nombre, datos in suites:
        if datos:
            nombres.append(nombre)
            valores.append(datos["resumen"]["pct"])
    if nombres:
        ax[1].bar(nombres, valores, color=VERDE)
        ax[1].set_ylim(0, 110)
        ax[1].set_ylabel("%")
        ax[1].set_title("Suites de robustez y seguridad")
        ax[1].tick_params(axis="x", rotation=20)
        ax[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(SALIDA / "fig4_juez_suites.png", dpi=140)
    plt.close(fig)
    print("  fig4_juez_suites.png")


def fig_waterfall():
    """Waterfall (Gantt) aproximado del trace con más spans en el log."""
    from collections import defaultdict
    log = RAIZ / "logs" / "agente.log"
    if not log.exists():
        return
    traces = defaultdict(list)
    for linea in log.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(linea)
        except Exception:
            continue
        if ev.get("openinference.span.kind") and float(ev.get("duracion_ms") or 0) > 0:
            traces[ev.get("trace_id")].append(ev)
    if not traces:
        return
    tr_id, spans = max(traces.items(), key=lambda kv: len(kv[1]))
    spans = spans[:12]
    colmap = {"AGENT": AZUL, "LLM": NARANJA, "TOOL": VERDE, "RETRIEVER": "#7c3aed"}
    ys, widths, labels, colors = [], [], [], []
    for i, s in enumerate(spans):
        ys.append(i)
        widths.append(max(float(s.get("duracion_ms") or 0), 1.0))
        labels.append(f"{s.get('openinference.span.kind')} · {s.get('nombre')}")
        colors.append(colmap.get(s.get("openinference.span.kind"), GRIS))
    offsets, acc = [], 0.0
    for w in widths:
        offsets.append(acc)
        acc += w
    fig, ax = plt.subplots(figsize=(8.5, 0.45 * len(spans) + 1.2))
    ax.barh(ys, widths, left=offsets, color=colors)
    ax.set_yticks(ys)
    ax.set_yticklabels(labels, fontsize=7)
    ax.invert_yaxis()
    ax.set_xlabel("ms (offset acumulado del trace)")
    ax.set_title(f"Waterfall de spans — trace {tr_id}")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(SALIDA / "fig5_waterfall.png", dpi=140)
    plt.close(fig)
    print("  fig5_waterfall.png")


def main():
    print("Generando figuras en", SALIDA)
    fig_bateria()
    fig_observabilidad()
    fig_golden()
    fig_juez_suites()
    fig_waterfall()
    print("Listo.")


if __name__ == "__main__":
    main()
