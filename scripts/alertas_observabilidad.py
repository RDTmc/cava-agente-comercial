"""Alertas de observabilidad de CAVA (checklist de la guía).

Lee `logs/agente.log` (spans OpenInference) y evalúa umbrales de producción:

  - Latencia p95 del turno (AGENT)      > 5.000 ms
  - Pico de tokens por turno            > 15.000
  - TTFT p95 (LLM)                      > 600 ms
  - Tool Failure Rate                   > 2.5 %
  - Tokens por segundo (LLM)            < 45 t/s

Salida: docs/alertas_resultado.json (+ salida por consola).

Uso:
    python scripts/alertas_observabilidad.py
"""

import argparse
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LOG = RAIZ / "logs" / "agente.log"

UMBRALES = {
    "latencia_p95_ms": 5000.0,
    "tokens_max_turno": 15000,
    "ttft_p95_ms": 600.0,
    "tool_failure_pct": 2.5,
    "tokens_por_seg": 45.0,
}


def _p95(valores):
    if not valores:
        return None
    v = sorted(valores)
    return v[min(len(v) - 1, int(len(v) * 0.95))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "docs" / "alertas_resultado.json"))
    args = ap.parse_args()

    if not LOG.exists():
        print(f"No existe {LOG}")
        return

    por_trace = defaultdict(lambda: {"tokens": 0, "costo": 0.0, "lat_max": 0.0})
    lat_agente, ttft_llm, tps_llm = [], [], []
    tools_total = tools_error = 0

    with open(LOG, encoding="utf-8", errors="replace") as fh:
        for linea in fh:
            try:
                ev = json.loads(linea)
            except Exception:
                continue
            kind = ev.get("openinference.span.kind")
            a = ev.get("atributos") or {}
            dur = float(ev.get("duracion_ms") or 0)
            tr = ev.get("trace_id") or "?"
            if kind == "AGENT" and dur > 0:
                lat_agente.append(dur)
                por_trace[tr]["lat_max"] = max(por_trace[tr]["lat_max"], dur)
            elif kind == "LLM":
                tk = int(a.get("llm.token_count.total") or 0)
                por_trace[tr]["tokens"] += tk
                por_trace[tr]["costo"] += float(a.get("llm.cost_usd") or 0)
                if a.get("llm.ttft_ms") is not None:
                    ttft_llm.append(float(a["llm.ttft_ms"]))
                if a.get("llm.tokens_per_sec"):
                    tps_llm.append(float(a["llm.tokens_per_sec"]))
            elif kind == "TOOL":
                tools_total += 1
                if ev.get("exito") is False:
                    tools_error += 1

    tokens_max = max((v["tokens"] for v in por_trace.values()), default=0)
    costo_total = sum(v["costo"] for v in por_trace.values())
    tool_fail_pct = (100.0 * tools_error / tools_total) if tools_total else 0.0

    metricas = {
        "traces": len(por_trace),
        "latencia_p95_ms": _p95(lat_agente),
        "latencia_p50_ms": (statistics.median(lat_agente) if lat_agente else None),
        "ttft_p95_ms": _p95(ttft_llm),
        "ttft_prom_ms": (round(statistics.mean(ttft_llm), 1) if ttft_llm else None),
        "tokens_por_seg_prom": (round(statistics.mean(tps_llm), 1) if tps_llm else None),
        "tokens_max_turno": tokens_max,
        "tool_failure_pct": round(tool_fail_pct, 2),
        "costo_total_usd": round(costo_total, 6),
    }

    alertas = []

    def check(nombre, valor, umbral, condicion, detalle):
        dispara = valor is not None and condicion(valor)
        alertas.append({"alerta": nombre, "valor": valor, "umbral": umbral,
                        "dispara": dispara, "detalle": detalle})

    check("latencia_p95_ms", metricas["latencia_p95_ms"], UMBRALES["latencia_p95_ms"],
          lambda v: v > UMBRALES["latencia_p95_ms"], "Latencia p95 del turno > 5 s")
    check("tokens_max_turno", metricas["tokens_max_turno"], UMBRALES["tokens_max_turno"],
          lambda v: v > UMBRALES["tokens_max_turno"], "Pico de tokens por turno > 15k")
    check("ttft_p95_ms", metricas["ttft_p95_ms"], UMBRALES["ttft_p95_ms"],
          lambda v: v > UMBRALES["ttft_p95_ms"], "TTFT p95 > 600 ms")
    check("tool_failure_pct", metricas["tool_failure_pct"], UMBRALES["tool_failure_pct"],
          lambda v: v > UMBRALES["tool_failure_pct"], "Tool Failure Rate > 2.5 %")
    check("tokens_por_seg_prom", metricas["tokens_por_seg_prom"], UMBRALES["tokens_por_seg"],
          lambda v: v < UMBRALES["tokens_por_seg"], "Throughput < 45 t/s")

    disparadas = [a for a in alertas if a["dispara"]]
    salida = {"fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
              "metricas": metricas, "alertas": alertas,
              "disparadas": len(disparadas)}

    Path(args.salida).write_text(json.dumps(salida, ensure_ascii=False, indent=2),
                                 encoding="utf-8")

    print("=" * 66)
    print("ALERTAS DE OBSERVABILIDAD — CAVA")
    print("=" * 66)
    for k, v in metricas.items():
        print(f"  {k:22s}: {v}")
    print("-" * 66)
    if disparadas:
        for a in disparadas:
            print(f"  [ALERTA] {a['alerta']} = {a['valor']} (umbral {a['umbral']})")
    else:
        print("  Sin alertas disparadas.")
    print(f"\nJSON -> {args.salida}")


if __name__ == "__main__":
    main()
