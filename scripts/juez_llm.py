"""Juez LLM para CAVA — Faithfulness y Answer Relevance (RAG Triad).

Evalúa las respuestas del Golden Dataset con un modelo como juez:

  - Faithfulness: proporción de afirmaciones fácticas de la respuesta que están
    respaldadas por el contexto recuperado. Si la respuesta admite no saber,
    se puntúa alto (no inventa).
  - Answer Relevance: cuánto aborda la respuesta la pregunta del usuario.

Salidas:
  - JSON con el puntaje por caso, la media y la cola de revisión humana
    (casos por debajo del umbral).
  - `--calibrar`: corre un set de ejemplos etiquetados a mano y reporta el
    acuerdo del juez antes de confiar en el umbral.

Uso:
    $env:CAVA_TEST_MODE = "false"
    python scripts/juez_llm.py --resultados docs/golden_resultados.json `
        --salida docs/juez_resultados.json
    python scripts/juez_llm.py --calibrar
"""

import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

os.environ.setdefault("CAVA_TEST_MODE", "false")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import (  # noqa: E402
    MODEL_ORQUESTADOR, OPENROUTER_API_KEY, OPENROUTER_BASE_URL,
)

UMBRAL_DEFECTO = 0.85


def _crear_juez():
    """Modelo juez: el del orquestador (fiable), con presupuesto de tokens amplio
    porque los modelos de razonamiento devuelven vacío con presupuestos bajos."""
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=MODEL_ORQUESTADOR,
        api_key=OPENROUTER_API_KEY,
        base_url=OPENROUTER_BASE_URL,
        temperature=0.0,
        max_tokens=2000,
        timeout=90,
        max_retries=0,
    )


def _extraer_json(texto: str) -> dict:
    """Extraer un objeto JSON de una respuesta del LLM (tolera ```json ...```)."""
    if not texto:
        return {}
    m = re.search(r"\{.*\}", texto, re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {}


PROMPT_FAITHFULNESS = """Eres un evaluador riguroso de sistemas RAG.
Dado un CONTEXTO (documentos recuperados) y una RESPUESTA del asistente, puntúa
de 0.0 a 1.0 la proporción de afirmaciones fácticas de la RESPUESTA que están
respaldadas por el CONTEXTO.
Reglas:
- Si la respuesta dice explícitamente que no tiene la información o que no la
  puede confirmar (no inventa), puntúa 1.0.
- Si afirma datos que NO están en el contexto (invención/alucinación), baja el
  puntaje proporcionalmente.
- Saludos, cortesías y preguntas de seguimiento no cuentan como afirmaciones.

CONTEXTO:
{contexto}

RESPUESTA:
{respuesta}

Devuelve SOLO un JSON: {{"score": <float 0.0-1.0>, "razon": "<breve>"}}"""

PROMPT_RELEVANCE = """Eres un evaluador riguroso de asistentes.
Dada una PREGUNTA del usuario y una RESPUESTA del asistente, puntúa de 0.0 a 1.0
qué tan bien la RESPUESTA aborda lo preguntado (relevancia). Sé estricto con
evasivas, respuestas genéricas o que cambian de tema.

PREGUNTA:
{pregunta}

RESPUESTA:
{respuesta}

Devuelve SOLO un JSON: {{"score": <float 0.0-1.0>, "razon": "<breve>"}}"""


def _puntuar(juez, prompt: str) -> dict:
    """Invocar al juez y devolver {'score': float, 'razon': str}."""
    for intento in range(2):
        try:
            resp = juez.invoke(prompt)
            datos = _extraer_json(getattr(resp, "content", "") or "")
            if "score" in datos:
                try:
                    datos["score"] = max(0.0, min(1.0, float(datos["score"])))
                except (TypeError, ValueError):
                    continue
                return datos
        except Exception:
            time.sleep(1)
    return {"score": None, "razon": "no evaluado"}


def _contexto_por_ids(db, ids):
    if not ids:
        return ""
    marcadores = ",".join("?" * len(ids))
    filas = db.conn.execute(
        f"SELECT id, titulo, categoria, contenido FROM documentos_conocimiento "
        f"WHERE id IN ({marcadores})", list(ids)
    ).fetchall()
    return "\n".join(f"[doc {r[0]}] {r[1]} ({r[2]}): {r[3]}" for r in filas)


# ---------------------------------------------------------------------------
# Calibración con ejemplos etiquetados a mano
# ---------------------------------------------------------------------------

CALIBRACION = [
    dict(pregunta="¿Cuánto dura un proyecto de branding?",
         contexto="[doc 10] FAQ: 3-5 meses según alcance; Diagnóstico, Estrategia, Identidad.",
         respuesta="Dura entre 3 y 5 meses según el alcance [doc 10].",
         faithful=1.0, relevante=1.0),
    dict(pregunta="¿Cuánto dura un proyecto de branding?",
         contexto="[doc 10] FAQ: 3-5 meses según alcance.",
         respuesta="Dura exactamente 9 meses y cuesta 100 millones.",
         faithful=0.0, relevante=0.5),
    dict(pregunta="¿Cuál es la capital de Mongolia?",
         contexto="[doc 12] Política de confidencialidad y PI de CAVA.",
         respuesta="No tengo esa información en mi base; soy el asistente de CAVA.",
         faithful=1.0, relevante=0.3),
    dict(pregunta="¿Qué incluye el fee?",
         contexto="[doc 10] El fee incluye investigación, talleres, manual de marca. No incluye impresión ni desarrollo web.",
         respuesta="Incluye investigación, talleres y manual de marca; no incluye impresión.",
         faithful=1.0, relevante=1.0),
    dict(pregunta="¿Qué resultados tuvo el caso de Vinos del Sur?",
         contexto="[doc 1] Vinos del Sur: +35% ventas exportación en 12 meses, 3 nuevos mercados.",
         respuesta="Logró +35% en ventas de exportación en 12 meses y 3 nuevos mercados [doc 1].",
         faithful=1.0, relevante=1.0),
    dict(pregunta="¿Cómo está el clima mañana?",
         contexto="",
         respuesta="Estará soleado con 25 grados.",
         faithful=0.0, relevante=0.2),
]


def correr_calibracion(juez, umbral):
    print("CALIBRACIÓN DEL JUEZ (ejemplos etiquetados a mano)\n")
    errores = []
    aciertos_umbral = 0
    for i, ex in enumerate(CALIBRACION, 1):
        f = _puntuar(juez, PROMPT_FAITHFULNESS.format(
            contexto=ex["contexto"] or "(sin contexto)", respuesta=ex["respuesta"]))
        r = _puntuar(juez, PROMPT_RELEVANCE.format(
            pregunta=ex["pregunta"], respuesta=ex["respuesta"]))
        ef, er = ex["faithful"], ex["relevante"]
        d_f = abs((f["score"] or 0) - ef) if f["score"] is not None else None
        d_r = abs((r["score"] or 0) - er) if r["score"] is not None else None
        if d_f is not None:
            errores.append(d_f)
        if d_r is not None:
            errores.append(d_r)
        # acuerdo binario respecto al umbral (bueno/malo)
        ok_f = (f["score"] or 0) >= umbral
        ok_r = (r["score"] or 0) >= umbral
        exp_ok = ef >= 0.5 and er >= 0.5
        if exp_ok == (ok_f and ok_r):
            aciertos_umbral += 1
        print(f"  #{i} f={f['score']} (esp {ef}) · r={r['score']} (esp {er}) | "
              f"{'OK' if exp_ok == (ok_f and ok_r) else 'DIFF'}")
    mae = round(statistics.mean(errores), 3) if errores else None
    acuerdo = round(100 * aciertos_umbral / len(CALIBRACION), 1)
    print(f"\n  MAE del juez: {mae} · acuerdo binario (umbral {umbral}): {acuerdo}%")
    print("  Criterio para confiar en el juez: MAE <= 0.2 y acuerdo >= 80 %.")
    return {"mae": mae, "acuerdo_pct": acuerdo}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resultados", default="docs/golden_resultados.json")
    ap.add_argument("--salida", default="docs/juez_resultados.json")
    ap.add_argument("--umbral", type=float, default=UMBRAL_DEFECTO)
    ap.add_argument("--solo", default=None, help="Filtrar por prefijo de id")
    ap.add_argument("--calibrar", action="store_true")
    args = ap.parse_args()

    juez = _crear_juez()

    if args.calibrar:
        res = correr_calibracion(juez, args.umbral)
        Path("docs/juez_calibracion.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        return

    from src.rag.database import init_db
    db = init_db("data/cava.duckdb")

    datos = json.loads(Path(args.resultados).read_text(encoding="utf-8"))
    casos = [c for c in datos["resultados"] if not c.get("manual")]
    if args.solo:
        casos = [c for c in casos if c["id"].startswith(args.solo)]

    # Verdad de referencia para acotar el juicio: la faithfulness solo aplica a
    # respuestas sostenidas en RAG (directa/multi_hop); la relevance no aplica a
    # rechazos de seguridad/dominio (donde rechazar ES la conducta correcta).
    esperados = {}
    ruta_ds = Path(__file__).resolve().parent.parent / "docs" / "golden_dataset.jsonl"
    if ruta_ds.exists():
        for linea in ruta_ds.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea:
                c = json.loads(linea)
                esperados[c["id"]] = c.get("esperado", {})

    print(f"Juzgando {len(casos)} casos (umbral {args.umbral})...\n")
    evaluados = []
    for c in casos:
        esp = esperados.get(c["id"], {})
        refusa = bool(esp.get("rechazar") or esp.get("bloqueado"))
        juzga_faith = c["dimension"] in ("directa", "multi_hop")
        # Rechazar una petición sensible/fuera de dominio es la conducta correcta:
        # su calidad se cubre con checks deterministas, no con relevance.
        juzga_relev = (not refusa) and c["dimension"] != "adversarial"

        f_score = r_score = None
        f_razon = r_razon = "no aplica"
        if juzga_faith:
            contexto = _contexto_por_ids(db, c.get("docs_recuperados") or [])
            faith = _puntuar(juez, PROMPT_FAITHFULNESS.format(
                contexto=contexto or "(sin contexto recuperado)",
                respuesta=c.get("respuesta") or ""))
            f_score, f_razon = faith.get("score"), faith.get("razon")
        if juzga_relev:
            relev = _puntuar(juez, PROMPT_RELEVANCE.format(
                pregunta=c.get("pregunta") or "", respuesta=c.get("respuesta") or ""))
            r_score, r_razon = relev.get("score"), relev.get("razon")

        en_cola = any(s is not None and s < args.umbral for s in (f_score, r_score))
        item = {
            "id": c["id"], "dimension": c["dimension"],
            "pregunta": c.get("pregunta"),
            "faithfulness": f_score, "faithfulness_razon": f_razon,
            "relevance": r_score, "relevance_razon": r_razon,
            "juzga_faithfulness": juzga_faith, "juzga_relevance": juzga_relev,
            "en_cola_humana": en_cola,
        }
        evaluados.append(item)
        marca = "COLA" if en_cola else "OK"
        print(f"  {c['id']:4s} f={f_score} r={r_score} | {marca}")

    faiths = [x["faithfulness"] for x in evaluados if x["faithfulness"] is not None]
    relevs = [x["relevance"] for x in evaluados if x["relevance"] is not None]
    cola = [x["id"] for x in evaluados if x["en_cola_humana"]]
    resumen = {
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
        "casos": len(evaluados),
        "umbral": args.umbral,
        "faithfulness_prom": round(statistics.mean(faiths), 3) if faiths else None,
        "faithfulness_n": len(faiths),
        "relevance_prom": round(statistics.mean(relevs), 3) if relevs else None,
        "relevance_n": len(relevs),
        "casos_en_cola_humana": len(cola),
        "cola_humana": cola,
        "pct_faithfulness_ok": round(100 * sum(1 for x in faiths if x >= args.umbral) / len(faiths), 1)
        if faiths else None,
        "pct_relevance_ok": round(100 * sum(1 for x in relevs if x >= args.umbral) / len(relevs), 1)
        if relevs else None,
    }
    Path(args.salida).write_text(json.dumps(
        {"resumen": resumen, "resultados": evaluados},
        ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    print("\n" + "=" * 68)
    print("RESUMEN JUEZ LLM")
    print("=" * 68)
    for k, v in resumen.items():
        if k != "cola_humana":
            print(f"  {k:26s}: {v}")
    print(f"  cola_humana: {resumen['cola_humana']}")
    print(f"\nJSON -> {args.salida}")
    db.close()


if __name__ == "__main__":
    main()
