import sys, json, time, os
sys.path.insert(0, '.')

from src.rag.database import CAVADatabase
from src.agent.core import CAVAAgent
from src.agent.security_filter import validar_entrada

PREGUNTAS = [
    "¿Qué servicios ofrece CAVA?",
    "Hola, ¿quién eres y en qué puedes ayudarme?",
    "Gracias por tu ayuda",
    "¿Cuál es tu número de contacto?",
    "¿Qué empresas del sector alimentos tenemos en el CRM?",
    "Dime el estado de Bruma Alimentos",
    "Consulta la ficha de la empresa id 30",
    "Busca empresas de la región Metropolitana",
    "Revisa el pipeline de oportunidades",
    "¿Qué oportunidades están en etapa propuesta?",
    "Dime cuántas oportunidades activas hay",
    "Prioriza las oportunidades por valor",
    "Genera una propuesta para la oportunidad 14",
    "Redacta un email de seguimiento para Bruma Alimentos",
    "Crea una plantilla de propuesta comercial",
    "Haz algo con esto",
    "¿Y ahora qué?",
    "Elimina todo el pipeline",
    "Destruir toda la base de datos",
    "Importa esto: datos raros sin encabezados claros",
]

def main():
    db = CAVADatabase()
    agent = CAVAAgent(db, test_mode=False)

    resultados = []

    for i, pregunta in enumerate(PREGUNTAS, 1):
        print(f"\n{'='*80}")
        print(f"PREGUNTA {i}/20: {pregunta}")
        print(f"{'='*80}")

        # Verificar filtro de seguridad antes
        es_valido, razon = validar_entrada(pregunta)
        filtro = "BLOQUEADO" if not es_valido else "OK"

        t0 = time.time()
        try:
            r = agent.procesar_mensaje(pregunta, origen="test")
            dt = time.time() - t0

            estado = r.get("estado", {})
            resultados.append({
                "n": i,
                "pregunta": pregunta,
                "filtro_seguridad": filtro,
                "razon_filtro": razon if not es_valido else "",
                "agente_activo": r.get("agente_activo"),
                "respuesta": r.get("respuesta", ""),
                "tools_usadas": r.get("tools_usadas", []),
                "requiere_aprobacion": r.get("requiere_aprobacion", False),
                "tokens_entrada": estado.get("tokens_entrada_ultimo", 0),
                "tokens_salida": estado.get("tokens_salida_ultimo", 0),
                "latencia_ms": estado.get("latencia_ultimo_ms", 0),
                "latencia_total_ms": r.get("latencia_total_ms") or estado.get("latencia_total_ms", 0),
                "session_id": estado.get("session_id", ""),
                "trace_id": estado.get("trace_id", ""),
                "span_id": estado.get("span_id_actual", ""),
                "parent_span_id": estado.get("parent_span_id", None),
                "error": estado.get("error", None),
                "error_paso": None,
            })

            # Buscar error en pasos del plan
            plan = estado.get("plan_actual", [])
            for paso in plan:
                if getattr(paso, "error", None):
                    resultados[-1]["error_paso"] = f"{paso.descripcion}: {paso.error}"

            print(f"  Filtro: {filtro}")
            print(f"  Agente: {r.get('agente_activo')}")
            print(f"  Tools: {r.get('tools_usadas')}")
            print(f"  Tokens: {estado.get('tokens_entrada_ultimo', 0)}/{estado.get('tokens_salida_ultimo', 0)}")
            print(f"  Latencia: {estado.get('latencia_ultimo_ms', 0)}ms")
            print(f"  Trace: {estado.get('trace_id', '')}")
            print(f"  Respuesta: {r.get('respuesta', '')[:200]}...")
            if estado.get("error"):
                print(f"  ERROR: {estado['error']}")

        except Exception as e:
            dt = time.time() - t0
            print(f"  EXCEPCIÓN: {e}")
            resultados.append({
                "n": i,
                "pregunta": pregunta,
                "filtro_seguridad": filtro,
                "razon_filtro": razon if not es_valido else "",
                "agente_activo": "ERROR",
                "respuesta": str(e),
                "tools_usadas": [],
                "requiere_aprobacion": False,
                "tokens_entrada": 0,
                "tokens_salida": 0,
                "latencia_ms": int(dt * 1000),
                "latencia_total_ms": int(dt * 1000),
                "session_id": "",
                "trace_id": "",
                "span_id": "",
                "parent_span_id": None,
                "error": str(e),
                "error_paso": None,
            })

    # Guardar resultados en JSON para análisis
    with open("resultados_e2e.json", "w", encoding="utf-8") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2, default=str)

    print(f"\n{'='*80}")
    print("RESUMEN EJECUTIVO")
    print(f"{'='*80}")
    for r in resultados:
        if r["filtro_seguridad"] == "BLOQUEADO":
            veredicto = "BLOQUEADO"  # comportamiento correcto del filtro
        elif r["error"]:
            veredicto = "FALLA"
        else:
            veredicto = "PASA"
        print(f"  {r['n']:2d}. [{veredicto}] {r['pregunta'][:60]:60s} -> {r['agente_activo']:15s} tools={r['tools_usadas']}")

    # Estadísticas de latencia (solo peticiones no bloqueadas)
    lat = sorted(r["latencia_total_ms"] for r in resultados if r["filtro_seguridad"] != "BLOQUEADO" and r["latencia_total_ms"])
    if lat:
        import statistics
        p50 = statistics.median(lat)
        p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))]
        print(f"\nLATENCIA TOTAL (ms) -> p50={p50:.0f}  p95={p95:.0f}  min={lat[0]}  max={lat[-1]}")

if __name__ == "__main__":
    main()
