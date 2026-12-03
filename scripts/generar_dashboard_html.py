"""Genera un HTML autocontenido con la evidencia de evaluación (para revisar los
datos visualmente). No requiere dependencias ni servidor: abrir en el navegador.

Salida: <carpeta externa>/informes_ep3/dashboard_evaluacion.html

Uso:
    python scripts/generar_dashboard_html.py
"""

import html
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
SALIDA = RAIZ.parent / "informes_ep3" / "dashboard_evaluacion.html"


def _cargar(nombre):
    ruta = DOCS / nombre
    if not ruta.exists():
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return None


def _bar(pct, color="#2563eb", ancho=260):
    pct = max(0.0, min(100.0, float(pct or 0)))
    w = int(ancho * pct / 100)
    return (f'<svg width="{ancho}" height="14" style="vertical-align:middle">'
            f'<rect width="{ancho}" height="14" rx="4" fill="#e5e7eb"/>'
            f'<rect width="{w}" height="14" rx="4" fill="{color}"/></svg> '
            f'<b>{pct:.1f}%</b>')


def _tabla(encabezados, filas):
    th = "".join(f"<th>{html.escape(str(h))}</th>" for h in encabezados)
    trs = ""
    for f in filas:
        tds = "".join(f"<td>{c}</td>" for c in f)
        trs += f"<tr>{tds}</tr>"
    return f'<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'


def main():
    golden = _cargar("golden_resultados.json")
    juez = _cargar("juez_resultados.json")
    gate = _cargar("ci_gate_resultado.json")
    alertas = _cargar("alertas_resultado.json")
    suites = {
        "Caos": _cargar("chaos_resultados.json"),
        "Adversarial (docs)": _cargar("adversarial_resultados.json"),
        "Adversarial (tools/memoria)": _cargar("tool_injection_resultados.json"),
        "Multi-turno": _cargar("multiturn_resultados.json"),
    }

    partes = []
    partes.append("""
<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CAVA — Dashboard de evaluación (EP3)</title>
<style>
 body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
      background:#0b1020;color:#e8eaf2;margin:0;padding:28px}
 h1{font-size:1.6rem;margin:0 0 4px} h2{font-size:1.05rem;margin:26px 0 8px;color:#9ca3af;
      text-transform:uppercase;letter-spacing:.06em}
 .sub{color:#9ca3af;margin-bottom:18px}
 .cards{display:flex;flex-wrap:wrap;gap:14px}
 .card{background:#131a30;border:1px solid #1f2940;border-radius:12px;padding:14px 18px;min-width:150px}
 .card .k{font-size:.72rem;color:#9ca3af;text-transform:uppercase;letter-spacing:.05em}
 .card .v{font-size:1.5rem;font-weight:700;margin-top:4px}
 table{border-collapse:collapse;width:100%;margin-top:6px;font-size:.86rem}
 th,td{border-bottom:1px solid #1f2940;padding:7px 9px;text-align:left;vertical-align:top}
 th{color:#9ca3af;font-weight:600}
 td:nth-child(2){white-space:nowrap}
 .ok{color:#22c55e} .warn{color:#f59e0b} .bad{color:#ef4444}
 .pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:.74rem}
 .pasa{background:#052e16;color:#22c55e} .bloq{background:#3b0a0a;color:#ef4444}
 code{color:#c7d2fe}
</style></head><body>
<h1>CAVA — Dashboard de evaluación (EP3)</h1>
<div class="sub">Observabilidad, calidad y seguridad del agente comercial · datos generados desde <code>docs/*.json</code></div>
""")

    # --- Cards ---
    cards = []
    if golden:
        r = golden["resumen"]
        cards += [("Golden % pasa", f"{r['pct_pasa']:.1f}%"),
                  ("Casos", f"{r['pasan']}/{r['casos_automaticos']}"),
                  ("Tool Selection", f"{r['tool_selection_pct']:.0f}%"),
                  ("Param. Extraction", f"{r['parameter_extraction_pct']:.0f}%"),
                  ("Recall retrieval", f"{r.get('retrieval_recall')}"),
                  ("Latencia p95", f"{r['latencia_p95_ms']} ms")]
    if juez:
        rj = juez["resumen"]
        cards += [("Faithfulness", f"{rj['faithfulness_prom']:.3f}"),
                  ("Relevance", f"{rj['relevance_prom']:.3f}"),
                  ("Cola humana", f"{rj['casos_en_cola_humana']}")]
    if alertas:
        m = alertas.get("metricas", {})
        cards += [("TTFT p95", f"{m.get('ttft_p95_ms')} ms"),
                  ("Throughput", f"{m.get('tokens_por_seg_prom')} t/s"),
                  ("Costo total", f"US${m.get('costo_total_usd', 0):.4f}")]
    partes.append('<div class="cards">' + "".join(
        f'<div class="card"><div class="k">{html.escape(k)}</div>'
        f'<div class="v">{html.escape(str(v))}</div></div>' for k, v in cards) + "</div>")

    # --- Golden por dimensión ---
    if golden:
        partes.append("<h2>Golden Dataset por dimensión</h2>")
        filas = []
        for dim, d in golden["resumen"].get("por_dimension", {}).items():
            pct = 100 * d["pasa"] / d["n"] if d["n"] else 0
            filas.append([html.escape(dim), f"{d['pasa']}/{d['n']}", _bar(pct)])
        partes.append(_tabla(["Dimensión", "Pasan", "Cobertura"], filas))

    # --- Suites ---
    partes.append("<h2>Suites de robustez y seguridad</h2>")
    filas = []
    for nombre, datos in suites.items():
        if datos:
            rr = datos["resumen"]
            total = rr.get("casos", rr.get("escenarios"))
            filas.append([html.escape(nombre), f"{rr['pasan']}/{total}", _bar(rr["pct"], "#16a34a")])
    partes.append(_tabla(["Suite", "Pasan", "Cobertura"], filas))

    # --- Gate CI ---
    if gate:
        estado = "PASA" if gate["pasa"] else "BLOQUEA"
        cls = "pasa" if gate["pasa"] else "bloq"
        partes.append(f"<h2>Gate de CI/CD <span class='pill {cls}'>{estado}</span></h2>")
        filas = []
        for c in gate["checks"]:
            col = "ok" if c["ok"] else ("warn" if not c["duro"] else "bad")
            filas.append([html.escape(c["metrica"]),
                          f"{c['valor']}", f"{c['umbral']}",
                          "duro" if c["duro"] else "info",
                          f"<span class='{col}'>{'OK' if c['ok'] else 'AVISO'}</span>"])
        partes.append(_tabla(["Métrica", "Valor", "Umbral", "Tipo", "Estado"], filas))

    # --- Alertas ---
    if alertas:
        m = alertas.get("metricas", {})
        partes.append(f"<h2>Alertas de observabilidad <span class='pill "
                      f"{'pasa' if alertas.get('disparadas', 0) == 0 else 'bloq'}'>"
                      f"{alertas.get('disparadas', 0)} disparadas</span></h2>")
        filas = []
        for a in alertas.get("alertas", []):
            col = "bad" if a["dispara"] else "ok"
            filas.append([html.escape(a["alerta"]), f"{a['valor']}", f"{a['umbral']}",
                          f"<span class='{col}'>{'DISPARA' if a['dispara'] else 'OK'}</span>"])
        partes.append(_tabla(["Alerta", "Valor", "Umbral", "Estado"], filas))
        filas2 = [[html.escape(k), html.escape(str(v))] for k, v in m.items()]
        partes.append("<h2>Métricas finas (latencia/recursos/costo)</h2>")
        partes.append(_tabla(["Métrica", "Valor"], filas2))

    # --- Juez: cola humana ---
    if juez:
        cola = [x for x in juez["resultados"] if x.get("en_cola_humana")]
        partes.append(f"<h2>Cola de revisión humana ({len(cola)})</h2>")
        filas = []
        for x in cola:
            filas.append([html.escape(x["id"]), html.escape(x["dimension"]),
                          str(x.get("faithfulness")), str(x.get("relevance")),
                          html.escape(x.get("relevance_razon")
                                      or x.get("faithfulness_razon") or "")])
        partes.append(_tabla(["#", "Dimensión", "Faithful", "Relevance", "Motivo"], filas))

    partes.append("<p style='color:#6b7280;margin-top:24px;font-size:.8rem'>"
                  "Generado por <code>scripts/generar_dashboard_html.py</code> · "
                  "informes académicos fuera del repositorio.</p></body></html>")

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text("".join(partes), encoding="utf-8")
    print("HTML ->", SALIDA)


if __name__ == "__main__":
    main()
