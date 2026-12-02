"""Humo test H02 — Consulta de empresas del CRM con LLM real.

Valida el flujo más usado del chat comercial:
  pregunta de sector -> agente investigador -> tool de BD -> respuesta con
  empresas reales (sin datos test) y traza AGENT/TOOL completa.

Uso:
    $env:CAVA_TEST_MODE = "false"   # requiere OPENROUTER_API_KEY
    python scripts/humo_h02.py

Código de salida: 0 si pasa, 1 si falla.
"""

import os
import sys

os.environ.setdefault("CAVA_TEST_MODE", "false")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.rag.database import init_db  # noqa: E402
from src.agent.core import CAVAAgent  # noqa: E402

PREGUNTA = "¿Qué empresas del sector alimentos tenemos en el CRM?"


def main() -> int:
    db = init_db("data/cava.duckdb")

    # Verdad de referencia: empresas reales de Alimentos (excluyendo test)
    reales = db.buscar_empresas({"industria": "alimentos"}, limite=20)
    nombres_reales = [e["nombre"] for e in reales]
    print("Empresas reales de Alimentos en BD:", len(nombres_reales))
    for n in nombres_reales[:12]:
        print("   -", n)

    agente = CAVAAgent(db, test_mode=False)
    r = agente.procesar_mensaje(PREGUNTA, origen="test")

    respuesta = r.get("respuesta") or ""
    estado = r.get("estado") or {}
    trace_id = estado.get("trace_id")
    lat_total = r.get("latencia_total_ms", 0)

    print("\n--- RESULTADO DEL AGENTE ---")
    print("agente_activo:", r.get("agente_activo"))
    print("tools_usadas:", r.get("tools_usadas"))
    print("latencia_total_ms:", lat_total)
    print("trace_id:", trace_id)
    print("respuesta (primeros 800 chars):\n", respuesta[:800])

    checks = []
    checks.append(("respuesta no vacía", bool(respuesta.strip())))
    checks.append(("sin error de ejecución", not any(
        s in respuesta for s in ["Ocurrió un error", "name 'filtros'", "Traceback", "⚠️"]
    )))
    checks.append(("agente investigador", r.get("agente_activo") == "investigador"))
    checks.append(("usó herramienta de investigación/consulta", bool(
        set(r.get("tools_usadas") or []) & {"investigacion", "consultar_lead"}
    )))
    mencionadas = [n for n in nombres_reales if n.lower() in respuesta.lower()]
    checks.append((f"menciona >=2 empresas reales (encontradas={len(mencionadas)})",
                   len(mencionadas) >= 2))
    checks.append(("no muestra empresas test", "test" not in respuesta.lower()
                   and "pytest" not in respuesta.lower()))
    checks.append(("latencia registrada", lat_total > 0))
    checks.append(("trace_id presente", bool(trace_id)))

    print("\n--- CHECKS H02 ---")
    fallos = 0
    for nombre, ok in checks:
        print(f"  [{'PASA' if ok else 'FALLA'}] {nombre}")
        if not ok:
            fallos += 1

    print(f"\nVEREDICTO H02: {'PASA' if fallos == 0 else 'FALLA'} "
          f"({len(checks) - fallos}/{len(checks)})")

    # --- Evidencia en el log de observabilidad ---
    if trace_id:
        import json
        spans = []
        for linea in open("logs/agente.log", encoding="utf-8", errors="replace"):
            linea = linea.strip().lstrip("\ufeff")
            if not linea:
                continue
            try:
                ev = json.loads(linea)
            except Exception:
                continue
            if ev.get("trace_id") == trace_id:
                spans.append(ev)
        print(f"\nSpans del trace {trace_id}: {len(spans)}")
        for s in spans:
            print(f"   {s.get('openinference.span.kind'):6s} "
                  f"{s.get('nombre', '')[:40]:42s} "
                  f"{int(s.get('duracion_ms', 0)):6d}ms ok={s.get('exito')}")
        if not any(s.get("openinference.span.kind") == "TOOL" for s in spans):
            print("  [FALLA] falta span TOOL")
            fallos += 1

    db.close()
    return 0 if fallos == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
