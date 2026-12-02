# Observabilidad fina (EP3) — TTFT, costo, alertas y waterfall

Cierre de las brechas detectadas al contrastar la implementación con las guías
`Guia_Observabilidad_Agentes_IA.md` y `trazabilidad-agente-ia.netlify.app`.

## 1. Métricas finas de latencia, recursos y costo (IE2)

- **TTFT (Time To First Token)**: las llamadas LLM se invocan en **streaming**
  (`_invocar_stream`) y se mide el tiempo hasta el primer token. Se registra en
  el span LLM (`llm.ttft_ms`) y en `memoria_episodica.ttft_ms`.
- **Throughput**: `llm.tokens_per_sec` = tokens de salida / segundos del turno.
- **Costo**: `llm.cost_usd` (del proveedor, OpenRouter) por llamada; el costo del
  turno se acumula y se persiste en `memoria_episodica.costo_usd`.
  (El modelo `z-ai/glm-5.3-flash` es de costo 0; el campo queda registrado.)
- **Tokens**: por llamada y por turno (ya existente).

Valores de referencia (LLM real): TTFT ≈ 1.9 s, throughput ≈ 78 t/s,
1649 tokens de entrada / 246 de salida por turno.

## 2. Atributos OpenInference ampliados

| Span | Atributos añadidos |
| --- | --- |
| LLM | `llm.ttft_ms`, `llm.tokens_per_sec`, `llm.cost_usd` |
| TOOL | `tool.status` (`success`/`error`), `error.type` |
| RETRIEVER | `db.system`, `embeddings.model_name`, `retrieval.documents.count`, `retrieval.min_distance`, `retrieval.min_score` |

## 3. Circuit breaker y handoff (silent failures)

- **Circuit breaker**: tope estricto de **3 iteraciones por herramienta** en un
  turno (`MAX_ITERACIONES_TOOL`). Al excederse, la tool no se ejecuta, se emite
  un span `tool.status=circuit_breaker` (`error.type=MaxIterationsExceeded`) y se
  detiene el plan.
- **Handoff graceful**: al dispararse el breaker, el turno marca
  `handoff_humano=True` y responde con un mensaje de **derivación a revisión
  humana** (no expone el error crudo).

## 4. Alertas de producción

`scripts/alertas_observabilidad.py` evalúa el checklist de la guía sobre
`logs/agente.log`:

| Alerta | Umbral |
| --- | --- |
| Latencia p95 del turno | > 5.000 ms |
| Pico de tokens por turno | > 15.000 |
| TTFT p95 | > 600 ms |
| Tool Failure Rate | > 2.5 % |
| Throughput | < 45 t/s |

Salida: `docs/alertas_resultado.json` (métricas + alertas disparadas). Se muestra
en el dashboard (pestaña *Latencia fina / Alertas*).

## 5. Waterfall de spans

``scripts/generar_figuras.py` genera `fig5_waterfall.png`: un Gantt (waterfall)
del trace con más spans, con offset acumulado por span. Permite ver de inmediato
qué span domina la latencia (p. ej. el LLM o el Retriever).

## 6. Dashboard

El panel **«Evaluación avanzada»** (Métricas) añade:
- Pestaña **Latencia fina / Alertas** (TTFT, tokens/seg, costo, alertas).
- **Sandbox**: simulador de trazas (Session→Trace→Span) con escenarios
  (nominal, 429, bucle/circuit breaker, latencia Vector DB) y un waterfall de
  texto.

## 7. Reproducir

```powershell
python scripts/alertas_observabilidad.py
python scripts/generar_figuras.py      # incluye fig5_waterfall.png (fuera del repo)
```
