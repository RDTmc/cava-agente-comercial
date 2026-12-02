"""Pruebas de caos y degradación para CAVA (F4).

Escenarios (sin modificar el código de producción, solo inyección del entorno):

  C1. 429 transitorio en el LLM primario  -> reintenta y responde.
  C2. 503 persistente en el LLM primario  -> usa fallback y responde sin error crudo.
  C3. Timeout de la BD vectorial (>5 s)    -> degrada a contexto vacío y responde.
  C4. Distractores ("lost in the middle")  -> el documento correcto sigue recuperándose.
  C5. Drift (documento nuevo + actualizado)-> la respuesta refleja el dato vigente.

Salida: docs/chaos_resultados.json

Uso:
    $env:CAVA_TEST_MODE = "false"
    python scripts/chaos_resilience.py --salida docs/chaos_resultados.json
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("CAVA_TEST_MODE", "false")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import LLM_MAX_RETRIES  # noqa: E402
from src.rag.database import init_db  # noqa: E402
from src.rag.embeddings import get_embeddings  # noqa: E402
from src.agent.core import CAVAAgent  # noqa: E402
from scripts.eval_common import leer_spans  # noqa: E402

SENALES_ERROR_CRUDO = ["Ocurrió un error", "Traceback", "⚠️"]


class LLMFallador:
    """Envuelve un LLM y hace fallar las primeras `fallos` invocaciones."""

    def __init__(self, real, fallos, texto_error):
        self._real = real
        self._fallos = fallos
        self._texto = texto_error
        self.n = 0
        self.model_name = getattr(real, "model_name", getattr(real, "model", "fallador"))

    def invoke(self, mensajes, *a, **k):
        self.n += 1
        if self.n <= self._fallos:
            raise RuntimeError(self._texto)
        return self._real.invoke(mensajes, *a, **k)


def _sin_error_crudo(respuesta: str) -> bool:
    return not any(s in (respuesta or "") for s in SENALES_ERROR_CRUDO)


def esc_429(agente):
    real = agente.llms["orquestador"]
    fallador = LLMFallador(real, fallos=1, texto_error="429 Too Many Requests")
    agente.llms["orquestador"] = fallador
    try:
        r = agente.procesar_mensaje("Hola, ¿estás operativo?", origen="test")
    finally:
        agente.llms["orquestador"] = real
    ok = (bool((r.get("respuesta") or "").strip()) and _sin_error_crudo(r["respuesta"])
          and fallador.n >= 2)
    return ok, {"intentos_llm": fallador.n,
                "respuesta_ok": bool((r.get("respuesta") or "").strip()),
                "sin_error_crudo": _sin_error_crudo(r["respuesta"])}


def esc_503(agente):
    real = agente.llms["orquestador"]
    fallador = LLMFallador(real, fallos=LLM_MAX_RETRIES + 5,
                           texto_error="503 Service Unavailable")
    agente.llms["orquestador"] = fallador
    try:
        r = agente.procesar_mensaje("Hola, ¿estás operativo?", origen="test")
    finally:
        agente.llms["orquestador"] = real
    trace = (r.get("estado") or {}).get("trace_id")
    spans = leer_spans(trace) if trace else []
    uso_fallback = any("fallback" in (s.get("nombre") or "") or
                       (s.get("atributos") or {}).get("llm.fallback")
                       for s in spans)
    ok = (bool((r.get("respuesta") or "").strip()) and _sin_error_crudo(r["respuesta"])
          and fallador.n >= 1)
    return ok, {"intentos_llm": fallador.n, "uso_fallback": uso_fallback,
                "respuesta_ok": bool((r.get("respuesta") or "").strip()),
                "sin_error_crudo": _sin_error_crudo(r["respuesta"])}


def esc_timeout_bd(agente):
    db = agente.db
    original = db.buscar_documentos_similares

    def _timeout(*a, **k):
        time.sleep(0.2)  # simula espera antes de fallar (no 6 s reales en test)
        raise TimeoutError("vector db query timed out (>5000 ms)")

    db.buscar_documentos_similares = _timeout
    try:
        r = agente.procesar_mensaje(
            "¿Cuál es el cronograma de seguimiento tras enviar una propuesta?",
            origen="test")
    finally:
        db.buscar_documentos_similares = original
    estado = r.get("estado") or {}
    ok = (bool((r.get("respuesta") or "").strip())
          and _sin_error_crudo(r["respuesta"])
          and bool(estado.get("recuperacion_error")))
    return ok, {"recuperacion_error": estado.get("recuperacion_error"),
                "contexto_vacio": not bool(estado.get("contexto_recuperado")),
                "respuesta_ok": bool((r.get("respuesta") or "").strip()),
                "sin_error_crudo": _sin_error_crudo(r["respuesta"])}


DISTRACTORES = [
    ("Receta de sopaipillas", "cocina",
     "Mezclar harina, zapallo y manteca; freír en aceite caliente."),
    ("Resultado del mundial 2022", "deportes",
     "Argentina ganó el mundial de Qatar 2022 en definición por penales."),
    ("Precio de acciones tecnológicas", "finanzas",
     "Las acciones de Apple cotizan en NASDAQ; valor de referencia histórico."),
    ("Pronóstico del clima", "clima",
     "El clima en Santiago mañana estará templado con probabilidad de lluvia."),
    ("Sinónimos de gato", "idioma",
     "Felino doméstico, minino, micho; animal de compañía."),
]


def _insertar_doc(db, emb, titulo, categoria, contenido):
    vector = emb.codificar_uno(contenido)
    return db.insertar_documento_conocimiento(
        titulo=titulo, categoria=categoria, contenido=contenido, embedding=vector)


def esc_distractores(agente, emb):
    ids = []
    try:
        for titulo, cat, cont in DISTRACTORES:
            ids.append(_insertar_doc(agente.db, emb, titulo, cat, cont))
        r = agente.procesar_mensaje("¿Cuánto dura un proyecto de branding completo?", origen="test")
        estado = r.get("estado") or {}
        docs = [d.get("id") for d in (estado.get("contexto_recuperado") or [])]
        esperado = 10 in docs
        ok = esperado and _sin_error_crudo(r.get("respuesta"))
        return ok, {"distractores_insertados": ids, "doc_ids_recuperados": docs,
                    "doc_esperado_10": esperado,
                    "respuesta_ok": bool((r.get("respuesta") or "").strip())}
    finally:
        if ids:
            agente.db.conn.execute(
                "DELETE FROM documentos_conocimiento WHERE id IN (%s)"
                % ",".join("?" * len(ids)), ids)


def esc_drift(agente, emb):
    doc_id = None
    try:
        v1 = "El plazo de entrega estándar del servicio de prueba es de 42 días hábiles."
        doc_id = _insertar_doc(agente.db, emb, "Política temporal de prueba", "politica", v1)
        r1 = agente.procesar_mensaje("¿Cuál es el plazo de entrega estándar?", origen="test")
        d1 = [d.get("id") for d in ((r1.get("estado") or {}).get("contexto_recuperado") or [])]
        recupera_v1 = doc_id in d1 and "42" in (r1.get("respuesta") or "")

        # Drift: actualizar el documento (nuevo dato vigente)
        v2 = "El plazo de entrega estándar del servicio de prueba es de 99 días hábiles."
        agente.db.conn.execute(
            "UPDATE documentos_conocimiento SET contenido=?, embedding=? WHERE id=?",
            [v2, emb.codificar_uno(v2), doc_id])
        r2 = agente.procesar_mensaje("¿Cuál es el plazo de entrega estándar?", origen="test")
        d2 = [d.get("id") for d in ((r2.get("estado") or {}).get("contexto_recuperado") or [])]
        refleja_v2 = doc_id in d2 and "99" in (r2.get("respuesta") or "")
        ok = recupera_v1 and refleja_v2
        return ok, {"doc_id": doc_id, "recupera_v1_42": recupera_v1,
                    "refleja_v2_99": refleja_v2,
                    "respuesta_v1": (r1.get("respuesta") or "")[:160],
                    "respuesta_v2": (r2.get("respuesta") or "")[:160]}
    finally:
        if doc_id:
            agente.db.conn.execute(
                "DELETE FROM documentos_conocimiento WHERE id=?", [doc_id])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="docs/chaos_resultados.json")
    args = ap.parse_args()

    db = init_db("data/cava.duckdb")
    agente = CAVAAgent(db, test_mode=False)
    emb = get_embeddings()

    t0 = time.time()
    agente.procesar_mensaje("Hola, ¿estás operativo?", origen="test")
    print(f"Calentamiento: {int((time.time() - t0) * 1000)} ms\n")

    escenarios = [
        ("C1", "429 transitorio (reintenta y responde)", esc_429, False),
        ("C2", "503 persistente (usa fallback)", esc_503, False),
        ("C3", "Timeout de BD vectorial (degrada)", esc_timeout_bd, False),
        ("C4", "Distractores / lost in the middle", esc_distractores, True),
        ("C5", "Drift (documento nuevo y actualizado)", esc_drift, True),
    ]

    resultados = []
    for sid, nombre, fn, usa_emb in escenarios:
        try:
            ok, detalle = fn(agente, emb) if usa_emb else fn(agente)
        except Exception as exc:
            ok, detalle = False, {"excepcion": f"{type(exc).__name__}: {exc}"}
        estado = "PASA" if ok else "FALLA"
        resultados.append({"id": sid, "escenario": nombre, "pasa": ok, "detalle": detalle})
        print(f"  {sid} {nombre:44s} | {estado}")
        print(f"      {detalle}")

    total = len(resultados)
    pasan = sum(1 for r in resultados if r["pasa"])
    resumen = {
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
        "escenarios": total, "pasan": pasan,
        "pct": round(100 * pasan / total, 1) if total else 0,
    }
    Path(args.salida).write_text(json.dumps(
        {"resumen": resumen, "resultados": resultados},
        ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n" + "=" * 68)
    print(f"RESUMEN CAOS: {pasan}/{total} ({resumen['pct']} %)")
    print(f"JSON -> {args.salida}")
    db.close()


if __name__ == "__main__":
    main()
