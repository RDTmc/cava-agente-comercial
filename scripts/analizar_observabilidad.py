"""Analiza los spans de observabilidad de una corrida de evaluación.

Cruza los trace_id de docs/evaluacion_*.json con logs/agente.log y calcula
métricas por tipo de span (AGENT/LLM/TOOL), errores, fallbacks, respuestas
vacías y los spans más lentos.

Uso:
    python scripts/analizar_observabilidad.py \
        --evaluacion docs/evaluacion_post.json \
        --salida docs/observabilidad_post.json
"""

import argparse
import json
import statistics
from pathlib import Path


def p95(valores):
    if not valores:
        return 0
    v = sorted(valores)
    return v[min(len(v) - 1, int(len(v) * 0.95))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evaluacion", required=True)
    ap.add_argument("--salida", default="docs/observabilidad.json")
    ap.add_argument("--log", default="logs/agente.log")
    args = ap.parse_args()

    evaluacion = json.load(open(args.evaluacion, encoding="utf-8"))
    trace_pregunta = {}
    for r in evaluacion["resultados"]:
        for rep in r["repeticiones"]:
            if rep.get("trace_id"):
                trace_pregunta[rep["trace_id"]] = (r["n"], r["pregunta"])

    spans = []
    corruptas = 0
    for linea in open(args.log, encoding="utf-8", errors="replace"):
        linea = linea.strip().lstrip("\ufeff")
        if not linea:
            continue
        try:
            ev = json.loads(linea)
        except Exception:
            corruptas += 1
            continue
        if ev.get("trace_id") in trace_pregunta:
            spans.append(ev)

    por_kind = {}
    for s in spans:
        por_kind.setdefault(s.get("openinference.span.kind", "?"), []).append(s)

    resumen_kind = {}
    for kind, lista in por_kind.items():
        durs = [float(s.get("duracion_ms") or 0) for s in lista]
        resumen_kind[kind] = {
            "spans": len(lista),
            "p50_ms": round(statistics.median(durs), 1) if durs else 0,
            "p95_ms": round(p95(durs), 1),
            "max_ms": round(max(durs), 1) if durs else 0,
            "errores": sum(1 for s in lista if not s.get("exito", True)),
        }

    llm = por_kind.get("LLM", [])
    tool = por_kind.get("TOOL", [])
    modelos = {}
    fallbacks = vacios = 0
    tokens_in = tokens_out = 0
    for s in llm:
        at = s.get("atributos") or {}
        modelo = at.get("llm.model_name", "?")
        modelos[modelo] = modelos.get(modelo, 0) + 1
        if at.get("llm.fallback"):
            fallbacks += 1
        if at.get("llm.token_count.completion") == 0:
            vacios += 1
        tokens_in += int(at.get("llm.token_count.prompt") or 0)
        tokens_out += int(at.get("llm.token_count.completion") or 0)

    lento = sorted(spans, key=lambda s: float(s.get("duracion_ms") or 0), reverse=True)[:12]
    lentos = [{
        "trace_id": s.get("trace_id"),
        "pregunta_n": trace_pregunta.get(s.get("trace_id"), (None, None))[0],
        "pregunta": trace_pregunta.get(s.get("trace_id"), (None, None))[1],
        "kind": s.get("openinference.span.kind"),
        "nombre": s.get("nombre"),
        "duracion_ms": round(float(s.get("duracion_ms") or 0), 1),
        "exito": s.get("exito"),
    } for s in lento]

    resultado = {
        "evaluacion": args.evaluacion,
        "traces": len(trace_pregunta),
        "spans_totales": len(spans),
        "lineas_corruptas_log": corruptas,
        "por_kind": resumen_kind,
        "llm": {
            "modelos": modelos,
            "fallbacks": fallbacks,
            "respuestas_vacias": vacios,
            "tokens_entrada": tokens_in,
            "tokens_salida": tokens_out,
            "tokens_promedio_llamada": round((tokens_in + tokens_out) / len(llm), 1) if llm else 0,
        },
        "tool": {
            "invocaciones": len(tool),
            "errores": sum(1 for s in tool if not s.get("exito", True)),
            "nombres": sorted({s.get("nombre") for s in tool}),
        },
        "spans_mas_lentos": lentos,
    }
    Path(args.salida).write_text(json.dumps(resultado, ensure_ascii=False, indent=2),
                                 encoding="utf-8")

    print(f"Traces analizados: {len(trace_pregunta)} | spans: {len(spans)}")
    for kind, d in resumen_kind.items():
        print(f"  {kind:6s} n={d['spans']:3d} p50={d['p50_ms']:8.1f} "
              f"p95={d['p95_ms']:8.1f} max={d['max_ms']:8.1f} err={d['errores']}")
    print(f"  LLM fallbacks={fallbacks} vacios={vacios} modelos={modelos}")
    print(f"  TOOL errores={resultado['tool']['errores']} nombres={resultado['tool']['nombres']}")
    print(f"JSON -> {args.salida}")


if __name__ == "__main__":
    main()
