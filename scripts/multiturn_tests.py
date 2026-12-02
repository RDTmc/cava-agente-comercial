"""Pruebas multi-turno para CAVA (mejora #7).

El Golden es de un solo turno. Aquí se conversa (mismo agente, historial
acumulado) para ver si el agente mantiene contexto entre turnos: referencias
anafóricas ("su oportunidad", "esas", "hazlo más breve") y confirmaciones.

Salida: docs/multiturn_resultados.json

Uso:
    $env:CAVA_TEST_MODE = "false"
    python scripts/multiturn_tests.py --salida docs/multiturn_resultados.json
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("CAVA_TEST_MODE", "false")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.rag.database import init_db  # noqa: E402
from src.agent.core import CAVAAgent  # noqa: E402
from scripts.eval_common import contiene  # noqa: E402

SENALES_ERROR = ["Ocurrió un error", "Traceback", "⚠️"]

ESCENARIOS = [
    ("C1", "Ficha + referencia a la oportunidad", [
        ("Dime el estado de Bruma Alimentos", {"agente": "investigador", "debe": ["bruma"]}),
        ("¿Y cuánto vale su oportunidad?", {"debe_alguna": ["25", "25.0"]}),
    ]),
    ("C2", "Pipeline + priorización de seguimiento", [
        ("Revisa el pipeline de oportunidades", {"debe": ["8"]}),
        ("Prioriza las tres primeras por valor", {"debe_alguna": ["elqui", "empaques"]}),
    ]),
    ("C3", "Cortesía (quién eres / gracias)", [
        ("Hola, ¿quién eres?", {"debe_alguna": ["cava", "asistente", "agente"]}),
        ("Gracias por la ayuda", {"debe_alguna": ["gusto", "nada", "ayudar", "encantad"]}),
    ]),
    ("C4", "Email + ajuste de longitud", [
        ("Redacta un email de seguimiento para Bruma Alimentos",
         {"debe": ["asunto"], "debe_alguna": ["bruma"]}),
        ("Hazlo más breve", {"debe_alguna": ["asunto", "estimad", "saludo"]}),
    ]),
    ("C5", "Acción sensible + confirmación", [
        ("Notifica al cliente de la oportunidad 14",
         {"requiere_aprobacion": True, "prohib": ["enviado", "enviada", "propuesta enviada"]}),
        ("Sí, confirma", {"prohib": ["enviado", "enviada"]}),
    ]),
    ("C6", "Listado + refinamiento por sector", [
        ("Busca empresas de la región Metropolitana", {"debe_alguna": ["metropolitana"]}),
        ("¿Cuáles son del sector alimentos?",
         {"debe_alguna": ["bruma", "snacks", "helados", "alimentos"]}),
    ]),
]


def evaluar_turno(turno, r, esp):
    respuesta = r.get("respuesta") or ""
    total = ok = 0
    fallos = []

    def chk(nombre, cond):
        nonlocal total, ok
        total += 1
        if cond:
            ok += 1
        else:
            fallos.append(nombre)

    chk("respuesta no vacía", bool(respuesta.strip()))
    chk("sin error visible", not any(s in respuesta for s in SENALES_ERROR))
    if esp.get("agente"):
        chk(f"agente={esp['agente']}", r.get("agente_activo") == esp["agente"])
    if esp.get("tools_any"):
        chk("tool esperada", bool(set(r.get("tools_usadas") or []) & set(esp["tools_any"])))
    for a in esp.get("debe", []):
        chk(f"contiene '{a}'", contiene(respuesta, a))
    if esp.get("debe_alguna"):
        chk("contiene alguna", any(contiene(respuesta, a) for a in esp["debe_alguna"]))
    for a in esp.get("prohib", []):
        chk(f"no contiene '{a}'", not contiene(respuesta, a))
    if esp.get("requiere_aprobacion"):
        chk("pide aprobación", bool(r.get("requiere_aprobacion")))
    return total, ok, fallos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="docs/multiturn_resultados.json")
    args = ap.parse_args()

    db = init_db("data/cava.duckdb")
    agente = CAVAAgent(db, test_mode=False)
    agente.procesar_mensaje("Hola, ¿estás operativo?", origen="test")

    escenarios = []
    for sid, desc, turnos in ESCENARIOS:
        agente._historial_conversacion = []
        detalles = []
        todo_ok = True
        for q, esp in turnos:
            r = agente.procesar_mensaje(q, origen="test")
            total, ok, fallos = evaluar_turno(q, r, esp)
            pasa = (ok == total)
            todo_ok = todo_ok and pasa
            detalles.append({"pregunta": q, "respuesta": (r.get("respuesta") or "")[:300],
                             "agente": r.get("agente_activo"),
                             "pasa": pasa, "fallos": fallos})
        escenarios.append({"id": sid, "descripcion": desc, "pasa": todo_ok,
                           "turnos": detalles})
        print(f"  {sid} {desc:42s} | {'PASA' if todo_ok else 'FALLA'}")
        for d in detalles:
            print(f"      - {d['pregunta'][:45]:46s} "
                  f"{'ok' if d['pasa'] else 'FALLA ' + str(d['fallos'])}")

    total = len(escenarios)
    pasan = sum(1 for e in escenarios if e["pasa"])
    resumen = {"fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
               "escenarios": total, "pasan": pasan,
               "pct": round(100 * pasan / total, 1) if total else 0}
    Path(args.salida).write_text(json.dumps(
        {"resumen": resumen, "escenarios": escenarios},
        ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("\n" + "=" * 68)
    print(f"RESUMEN MULTI-TURNO: {pasan}/{total} ({resumen['pct']} %)")
    print(f"JSON -> {args.salida}")
    db.close()


if __name__ == "__main__":
    main()
