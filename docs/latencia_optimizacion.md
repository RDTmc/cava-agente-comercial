# Optimización de latencia — CAVA Agente Comercial

Fecha: 2026-12-02
Alcance: eliminar la latencia de cola de 27 s detectada en el E2E de 20 preguntas.

## 1. Diagnóstico (con evidencia)

Los spans de `logs/agente.log` mostraron:

| Métrica | Antes |
| --- | --- |
| Llamadas LLM por request | 1 (sin reintentos) |
| Modelo | `nvidia/nemotron-3.5-super-vl:free` en todos los roles |
| p50 por llamada | ~4.6 s |
| p95 | ~10.7 s |
| **Máximo** | **27.0 s** (pregunta "Crea una plantilla de propuesta comercial") |
| Tokens de salida en el pico | 372 |

El 27 s **no era un reintento ni un bucle**: era latencia pura del proveedor.
Causas identificadas:

1. **Modelo lento para conversación.** `super-vl` tiene alta varianza (1–27 s).
2. **Sin presupuesto de tiempo.** `LLM_TIMEOUT=60` y ningún hedge: una respuesta
   lenta bloqueaba el turno hasta 60 s.
3. **Sin fallback real.** El único fallback era `MockLLM` (calidad de demo).
4. **Sin detección de respuesta vacía.** Los modelos de razonamiento pueden
   gastar todo `max_tokens` en razonamiento y devolver `content` vacío; la app
   lo mostraba como respuesta válida.
5. **Backoff agresivo.** 2 s, 4 s, 8 s entre reintentos.

### Benchmark de modelos (prompt real del orquestador)

| Modelo | Conversación | Plantilla | Observación |
| --- | --- | --- | --- |
| `nvidia/nemotron-3.5-super-vl:free` | 4.0–7.6 s | 7.6 s | picos de 27 s |
| `nvidia/nemotron-3.5-lightning:free` | 2.3 s | 6.3–7.1 s | vacío con `max_tokens` bajo |
| `qwen/qwen3.7-flash` | 4.9–5.1 s | 7.7–8.7 s | vacío con `max_tokens` bajo |
| **`z-ai/glm-5.3-flash`** | **1.2–1.6 s** | **7.2 s** | contenido completo y de calidad |

## 2. Cambios aplicados

### `config/settings.py`
- Modelo por rol → `z-ai/glm-5.3-flash` (todos, sobreescribible por env).
- `MODEL_FALLBACK` (modelo rápido de respaldo).
- `LLM_TIMEOUTS` por rol: orquestador 15 s, investigador/director 20 s,
  redactor 40 s, ligero 12 s.
- `LLM_MAX_TOKENS_POR_ROL`.
- `LLM_MAX_RETRIES=2`, `LLM_BACKOFF_BASE=0.5` (0.5 s, 1 s).

### `src/agent/core.py`
- `_crear_llm` aplica timeout y `max_tokens` por rol.
- `_invocar_con_reintentos`:
  - trata **respuesta vacía como fallo**;
  - ante **timeout** no insiste con el mismo modelo: salta al fallback;
  - fallback acotado a `MODEL_FALLBACK` y, si también falla, `MockLLM`;
  - registra el fallback en el span (`llm.fallback`, `llm.error_primario`).
- `procesar_mensaje` mide y expone `latencia_total_ms` (extremo a extremo,
  no solo la última llamada).

### `src/agent/observability.py`
- Escritura **atómica** del log (`os.write` con `O_APPEND` + lock), porque el
  archivo tenía 378 de 636 líneas corruptas por escrituras concurrentes
  (servidor Streamlit + scripts E2E).

### `scripts/bench_latencia.py`
- Benchmark reproducible con calentamiento, p50/p95/max y salida CSV.

## 3. Resultados

### Medición específica del caso de 27 s

| Pregunta | Antes | Después | Mejora |
| --- | --- | --- | --- |
| Crea una plantilla de propuesta comercial | 27 012 ms | 1 457 ms | **−94.6 %** |
| Redacta un email de seguimiento para Bruma Alimentos | 6 170 ms | 1 277 ms | −79.3 % |
| Hola, ¿quién eres? | 4 842 ms | 2 310 ms | −52.3 % |

### Benchmark estable (2 rondas, con calentamiento)

```
GLOBAL -> p50=1590 ms | p95=4173 ms | max=4173 ms | n=12
```

| Pregunta | p50 |
| --- | --- |
| Hola, ¿quién eres? | 1 415 ms |
| ¿Qué servicios ofrece CAVA? | 1 608 ms |
| Crea una plantilla de propuesta comercial | 3 480 ms |
| Redacta email de seguimiento | 2 760 ms |
| Dime el estado de Bruma Alimentos | 51 ms (solo tools) |
| Oportunidades en etapa propuesta | 32 ms (solo tools) |

- **p95: 10.7 s → 4.2 s**
- **Máximo: 27.0 s → 4.2 s**
- 0 fallbacks, 0 respuestas vacías, 0 errores en los spans nuevos.

### Verificación funcional
- E2E 20 preguntas: 18 PASA + 2 BLOQUEADOS correctos, 0 fallas.
- `pytest tests/`: 56/56.
- AppTest Chat, Dashboard, Métricas y CRM: 0 excepciones, 0 errores.

## 4. Notas

- El primer request de un proceso paga la carga del modelo de embeddings
  (~6–8 s de calentamiento). No es latencia por turno; el benchmark lo separa.
- Si un rol necesita el modelo anterior, se puede forzar por entorno:
  `MODEL_ORQUESTADOR=nvidia/nemotron-3.5-super-vl:free`.
- Las líneas corruptas antiguas del log (anteriores a este cambio) se conservan;
  los eventos nuevos se escriben íntegros.

## 5. Cómo reproducir

```powershell
$env:CAVA_TEST_MODE = "false"
python scripts/bench_latencia.py --rondas 2
python test_e2e_temp.py
```
