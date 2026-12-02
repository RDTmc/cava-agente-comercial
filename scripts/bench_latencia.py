"""
Benchmark de latencia del agente CAVA.

Mide la latencia total extremo a extremo (no solo la última llamada LLM) de un
conjunto representativo de preguntas, con calentamiento previo para descartar
el costo de carga del modelo de embeddings.

Uso:
    python scripts/bench_latencia.py            # 2 rondas
    python scripts/bench_latencia.py --rondas 3
    python scripts/bench_latencia.py --csv      # salida CSV

Requiere CAVA_TEST_MODE=false y OPENROUTER_API_KEY (usa LLM real).
"""

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.rag.database import CAVADatabase  # noqa: E402
from src.agent.core import CAVAAgent  # noqa: E402

PREGUNTAS = [
    "Hola, ¿quién eres y en qué puedes ayudarme?",
    "¿Qué servicios ofrece CAVA?",
    "Crea una plantilla de propuesta comercial",
    "Redacta un email de seguimiento para Bruma Alimentos",
    "Dime el estado de Bruma Alimentos",
    "¿Qué oportunidades están en etapa propuesta?",
]

PREGUNTA_CALENTAMIENTO = "Hola, ¿estás operativo?"


def _p95(valores):
    if not valores:
        return 0
    ordenados = sorted(valores)
    idx = min(len(ordenados) - 1, int(len(ordenados) * 0.95))
    return ordenados[idx]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rondas", type=int, default=2)
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args()

    db = CAVADatabase()
    agente = CAVAAgent(db, test_mode=False)

    # Calentamiento: carga embeddings y conexiones, no se mide
    t0 = time.time()
    agente.procesar_mensaje(PREGUNTA_CALENTAMIENTO, origen="test")
    print(f"Calentamiento: {int((time.time() - t0) * 1000)} ms\n")

    por_pregunta = {p: [] for p in PREGUNTAS}
    filas = []
    for ronda in range(1, args.rondas + 1):
        for pregunta in PREGUNTAS:
            r = agente.procesar_mensaje(pregunta, origen="test")
            ms = r.get("latencia_total_ms", 0)
            por_pregunta[pregunta].append(ms)
            filas.append((ronda, ms, r.get("agente_activo"), pregunta))
            print(f"  ronda {ronda} | {ms:6d} ms | {r.get('agente_activo'):17s} | {pregunta[:50]}")

    if args.csv:
        print("\nronda,latencia_total_ms,agente,pregunta")
        for ronda, ms, agente_activo, pregunta in filas:
            print(f'{ronda},{ms},{agente_activo},"{pregunta}"')

    print("\nResumen por pregunta (ms):")
    for pregunta, valores in por_pregunta.items():
        print(f"  p50={statistics.median(valores):6.0f}  max={max(valores):6d}  {pregunta[:55]}")

    todos = [v for valores in por_pregunta.values() for v in valores]
    print(
        f"\nGLOBAL -> p50={statistics.median(todos):.0f} ms | "
        f"p95={_p95(todos):.0f} ms | max={max(todos)} ms | n={len(todos)}"
    )
    db.close()


if __name__ == "__main__":
    main()
