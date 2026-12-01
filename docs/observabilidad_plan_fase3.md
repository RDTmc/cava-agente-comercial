# Análisis e Incorporación: Observabilidad y Trazabilidad de Agentes IA

## Fuentes analizadas

| # | Fuente | URL | Estado | Contenido |
|---|--------|-----|--------|-----------|
| 1 | Guía de Observabilidad de Agentes IA | https://observabilidad-guia.netlify.app/ | ✅ Leído completo | 10 secciones + checklist de producción |
| 2 | Trazabilidad y Observabilidad de Agentes IA | https://trazabilidad-agente-ia.netlify.app/#inicio | ✅ Leído completo | 4 módulos + referencias técnicas |

**Porcentaje de revisión y captura: 100 %** (ambas fuentes leídas y analizadas en su totalidad).

---

## 1. Síntesis de ambas fuentes

### Guía de Observabilidad (observabilidad-guia.netlify.app)

**Conceptos clave:**
- **Observabilidad** = capacidad de inferir el estado interno de un agente basándose únicamente en sus salidas y telemetría externa (diferente al monitoreo, que solo dice "¿está vivo?")
- **4 razones fundamentales:** caja negra probabilística, debugging de alucinaciones, optimización financiera y de latencia, evaluación continua (guardrails)
- **Fallo en Silencio:** HTTP 200 OK pero fallo cognitivo interno. Solución: Circuit Breakers con `max_iterations <= 3`, timeout duro, fallback a humano
- **Tríada clásica:** Logs (qué/cuándo), Métricas (cuánto), Trazas (dónde/causalidad DAG)
- **Logs estructurados en JSON (RFC 8259)** con campos tipados: timestamp, session_id, user_id, model, prompt, reasoning, tool_called, tool_status, tokens_input, tokens_output, latency_seconds
- **5 familias de métricas y KPIs:**
  1. Latencia: Total E2E, TTFT < 600ms, Tokens/segundo > 45 t/s
  2. Costos financieros: costo por sesión, ratio tokens input/output (4:1 ideal), gasto horario
  3. Precisión/RAG: Context Precision > 0.85, Faithfulness > 0.95, Answer Relevance > 0.90
  4. Tasa de éxito: Goal Completion Rate > 92%, Human Escalation Rate < 8%
  5. Salud de herramientas: Tool Failure Rate < 2.5%, Tool Selection Precision > 96%
- **Matriz de herramientas:** LangSmith (LangChain/LangGraph), Langfuse (open source, self-hosted), OpenTelemetry + OpenInference (estándar abierto CNCF), Datadog LLM Observability
- **Checklist de producción:** logs JSON tipado, atributos OpenInference, Circuit Breaker <= 3, alerta latencia p95 (5.0s), alerta tokens > 15,000/sesión, handoff graceful a humano

### Trazabilidad de Agentes IA (trazabilidad-agente-ia.netlify.app)

**Modelo jerárquico OpenTelemetry:**
- **Session ID** (`sess_...`): conversación completa, agrupa N turnos, permanece constante en toda la conversación
- **Trace ID** (`tr_...`): 1 turno/prompt, latencia y costo extremo a extremo, se regenera por turno
- **Span ID** (`sp_...`): operación atómica, enlazada por `parent_span_id` al invocador

**Tipos de spans (OpenInference):**
| Tipo | Qué mide | Atributos clave |
|------|----------|-----------------|
| LLM Span | llamada de inferencia | `llm.model_name`, `llm.token_count.prompt`, `llm.token_count.completion`, `llm.ttft_ms` |
| Retriever Span | búsqueda semántica vectorial | `retrieval.documents.count`, `retrieval.top_k`, `retrieval.min_score`, `embedding.model_name` |
| Tool Span | función/API externa | `tool.name`, `tool.parameters`, `tool.output`, `http.status_code`, `error.type`, `error.message` |

**Referencias técnicas:** OpenTelemetry traces, OpenInference spec, W3C Trace Context, logging estructurado JSON.

---

## 2. Estado actual de CAVA vs estándar de ambas webs

| Estándar / Fuente | ¿Está en CAVA? | Archivo | Gap |
|-------------------|----------------|---------|-----|
| Session ID (conversación) | ⚠️ Parcial | `src/agent/memory/short_term.py` | No hay ID de sesión explícito |
| Trace ID por turno | ❌ Faltante | — | No existe |
| Span ID + parent_span_id | ❌ Faltante | — | No existe |
| LLM Span (tokens, latencia real) | ⚠️ Parcial | `src/agent/core.py:868` | Campos existen pero vienen a 0 |
| Tool Span (nombre, parámetros, error) | ⚠️ Parcial | `src/agent/core.py:868` | Sin span_id jerárquico |
| Logging estructurado JSON a archivo | ❌ Faltante | — | No existe |
| Circuit Breaker (`max_iterations <= 3`) | ⚠️ Parcial | `src/agent/core.py` | `recursion_limit=50` pero sin circuit breaker por tool |
| Métricas financieras (costo, ratio tokens) | ❌ Faltante | — | No se mide |
| Panel de logs en UI | ❌ Faltante | — | No existe |
| Checklist de producción | ❌ Faltante | — | Ninguno implementado |

---

## 3. Mapa de incorporación: estándar web → implementación CAVA

| Estándar web (fuente) | Qué implementar en CAVA | Dónde | Prioridad |
|----------------------|------------------------|-------|-----------|
| Session ID (trazabilidad) | Generar `session_id` al iniciar chat nuevo, persistir entre turnos | `src/agent/core.py` + `streamlit_app/app.py` | Crítica |
| Trace ID por turno (trazabilidad) | Generar `trace_id` por turno, propagar por todos los nodos del grafo | `src/agent/core.py` (`AgentState`, todos los nodos) | Crítica |
| Span ID + parent_span_id (trazabilidad) | Un span por paso del plan + un span por llamada LLM/tool | `src/agent/core.py` + `src/agent/observability.py` | Crítica |
| LLM Span (observabilidad) | Capturar `usage_metadata` de `ChatOpenAI`, medir `time.time()` antes/después | `src/agent/core.py` (`_invocar_con_reintentos`) | Crítica |
| Tool Span (observabilidad/trazabilidad) | Loggear herramienta: nombre, argumentos resumidos, resultado resumido, HTTP status | `src/agent/core.py` (`_llamar_tool`) | Crítica |
| Logging estructurado JSON (observabilidad) | `logging` a archivo `logs/agente.log` con trace_id y span_id | Nuevo `src/agent/observability.py` | Crítica |
| Circuit Breaker (observabilidad) | `max_iterations <= 3` por tool, timeout duro, fallback a humano | `src/agent/core.py` | Crítica |
| Métricas financieras (observabilidad) | Costo por sesión, ratio tokens input/output | `src/agent/observability.py` | Media |
| Panel de logs en UI (observabilidad) | Sección en Streamlit para ver logs y errores con trace_id | `streamlit_app/components/dashboard.py` | Media |
| OpenInference atributos (trazabilidad) | Convenciones `openinference.span.kind`, `llm.token_count.*`, `tool.name`, etc. | `src/agent/observability.py` | Crítica |

---

## 4. Propuesta de implementación Fase 3 (observabilidad)

### 4.1 Nuevo módulo: `src/agent/observability.py`

Responsabilidades:
- Configurar `logging` estructurado en JSON a `logs/agente.log`
- Generar `trace_id` y `span_id`
- Función `log_evento()` que emite payload JSON con: timestamp, trace_id, span_id, parent_span_id, openinference.span.kind, nombre, duracion_ms, atributos, exito, error
- Función `log_llamada_llm()` para LLM spans
- Función `log_ejecucion_tool()` para Tool spans
- Métricas financieras acumuladas por sesión

### 4.2 Extensión de `AgentState`

Agregar campos: `session_id`, `trace_id`, `span_id_actual`, `parent_span_id`.

### 4.3 Cambios en `core.py`

- `_invocar_con_reintentos`: medir `time.time()`, capturar `usage_metadata`, crear span LLM con `openinference.span.kind=LLM`
- `_llamar_tool`: crear span TOOL con `openinference.span.kind=TOOL`, `tool.name`, `tool.parameters`, `tool.output`, `http.status_code`
- `_nodo_planificar`: crear span AGENT raíz del turno
- `_nodo_guardar_memoria`: guardar trace_id, span_id en memoria episódica
- Circuit breaker: `max_iterations <= 3` por paso, fallback a humano

### 4.4 Panel de logs en Streamlit

Sección en dashboard para ver últimas líneas de `logs/agente.log`, filtrar por trace_id, ver errores recientes.

---

## 5. Recomendación de secuencia

1. **Completado:** Ambas webs leídas al 100 % y analizadas. Documentación creada en `docs/observabilidad_plan_fase3.md`.
2. **Siguiente:** Implementar Fase 3 observabilidad basada en el estándar de ambas webs + OpenTelemetry + OpenInference + lo que ya tiene CAVA.
3. **Después:** Volver a H01–H06 (pruebas de humo) usando los logs como herramienta de depuración.

¿Confirma que proceda con la implementación de la Fase 3 de observabilidad basada en este análisis de ambas fuentes?