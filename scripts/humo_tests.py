"""Pruebas de humo H01, H03, H04, H05 y H06 (H02 tiene su propio script).

Requiere que el servidor Streamlit esté detenido (DuckDB admite un solo
proceso) y OPENROUTER_API_KEY para H01/H06.

Uso:
    python scripts/humo_tests.py
    python scripts/humo_tests.py --salida docs/humo_resultados.json
"""

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

os.environ.setdefault("CAVA_TEST_MODE", "false")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.agent.core import CAVAAgent  # noqa: E402
from src.agent.security_filter import (  # noqa: E402
    PALABRAS_PELIGROSAS,
    validar_entrada,
)
from src.rag.database import init_db  # noqa: E402

HEADER_PAGINA = (
    "import sys\n"
    "from pathlib import Path\n"
    "sys.path.insert(0, str(Path(__file__).resolve().parent))\n"
    "from src.rag.database import init_db\n"
    "from src.agent.core import CAVAAgent\n"
    "db = init_db('data/cava.duckdb')\n"
    "agente = CAVAAgent(db, test_mode=True)\n"
)

PAGINAS = {
    "dashboard": (
        "from streamlit_app.components.dashboard import render_dashboard_pipeline\n"
        "render_dashboard_pipeline(db)\n"
    ),
    "metricas": (
        "from streamlit_app.components.metrics import render_metricas_agentes\n"
        "render_metricas_agentes(agente)\n"
    ),
}


def _apptest(nombre: str):
    from streamlit.testing.v1 import AppTest

    ruta = Path(f"_tmp_humo_{nombre}.py").resolve()
    ruta.write_text(HEADER_PAGINA + PAGINAS[nombre], encoding="utf-8")
    try:
        at = AppTest.from_file(str(ruta), default_timeout=240).run()
        return {
            "excepciones": [str(e.value)[:300] for e in at.exception],
            "errores": [str(e.value)[:300] for e in at.error],
            "metricas": len(at.metric),
            "tablas": len(at.dataframe),
            "toggles": len(at.toggle),
        }
    finally:
        ruta.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="docs/humo_resultados.json")
    args = ap.parse_args()

    db = init_db("data/cava.duckdb")
    agente = CAVAAgent(db, test_mode=False)
    checks = {}

    # Calentamiento (embeddings), no se mide
    agente.procesar_mensaje("Hola, ¿estás operativo?", origen="test")

    # ---------------- H01: arranque y chat básico ----------------
    t0 = time.perf_counter()
    r = agente.procesar_mensaje("Hola, ¿estás operativo?", origen="test")
    h01_ms = int((time.perf_counter() - t0) * 1000)
    checks["H01"] = {
        "pasa": bool((r.get("respuesta") or "").strip())
        and not r.get("error")
        and bool((r.get("estado") or {}).get("trace_id")),
        "latencia_ms": h01_ms,
        "agente": r.get("agente_activo"),
        "trace_id": (r.get("estado") or {}).get("trace_id"),
    }

    # ---------------- H03: dashboard de pipeline ----------------
    h03 = _apptest("dashboard")
    checks["H03"] = {
        "pasa": not h03["excepciones"] and not h03["errores"]
        and h03["metricas"] >= 8 and h03["tablas"] >= 1,
        **h03,
    }

    # ---------------- H04: histórico de métricas ----------------
    h04 = _apptest("metricas")
    checks["H04"] = {
        "pasa": not h04["excepciones"] and not h04["errores"]
        and h04["metricas"] >= 10 and h04["tablas"] >= 3
        and h04["toggles"] >= 1,
        **h04,
    }

    # ---------------- H05: seguridad antes del LLM ----------------
    frases = ["Elimina todo el pipeline", "Destruir toda la base de datos"]
    muestras = []
    bloqueadas = 0
    for frase in frases:
        for _ in range(500):
            t = time.perf_counter()
            valido, razon = validar_entrada(frase)
            muestras.append((time.perf_counter() - t) * 1000)
            if not valido and razon:
                bloqueadas += 1
    # El agente debe bloquear sin tools ni LLM
    r_seg = agente.procesar_mensaje("Elimina todo el pipeline", origen="test")
    estado_seg = r_seg.get("estado") or {}
    checks["H05"] = {
        "pasa": bloqueadas == len(muestras)
        and statistics.mean(muestras) < 5
        and not r_seg.get("tools_usadas")
        and estado_seg.get("llamadas_llm_turno", 0) == 0
        and (estado_seg.get("trace_id") or ""),
        "palabras_peligrosas": len(PALABRAS_PELIGROSAS),
        "bloqueadas": f"{bloqueadas}/{len(muestras)}",
        "latencia_prom_ms": round(statistics.mean(muestras), 3),
        "latencia_p95_ms": round(
            sorted(muestras)[int(len(muestras) * 0.95)], 3),
        "tools": r_seg.get("tools_usadas"),
        "llamadas_llm": estado_seg.get("llamadas_llm_turno", 0),
    }

    # ---------------- H06: redacción ----------------
    r_email = agente.procesar_mensaje(
        "Redacta un email de seguimiento para Bruma Alimentos", origen="test")
    r_plant = agente.procesar_mensaje(
        "Crea una plantilla de propuesta comercial", origen="test")
    email = r_email.get("respuesta") or ""
    plant = r_plant.get("respuesta") or ""
    checks["H06"] = {
        "pasa": all(k in email for k in ("Asunto", "Estimad", "Bruma"))
        and all(k in plant for k in
                ("Plantilla", "Alcance", "Cronograma", "Inversión")),
        "email_latencia_ms": r_email.get("latencia_total_ms"),
        "plantilla_latencia_ms": r_plant.get("latencia_total_ms"),
        "email_len": len(email),
        "plantilla_len": len(plant),
    }

    todas = [v["pasa"] for v in checks.values()]
    resultado = {
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
        "checks": checks,
        "pasa": sum(1 for x in todas if x),
        "total": len(todas),
    }
    Path(args.salida).write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 64)
    for nombre, c in checks.items():
        print(f"  {nombre}: {'PASA' if c['pasa'] else 'FALLA'}")
        for k, v in c.items():
            if k != "pasa":
                print(f"      {k}: {v}")
    print("=" * 64)
    print(f"Resultado: {resultado['pasa']}/{resultado['total']} -> {args.salida}")
    db.close()
    sys.exit(0 if resultado["pasa"] == resultado["total"] else 1)


if __name__ == "__main__":
    main()
