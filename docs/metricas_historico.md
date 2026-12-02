# Histórico de Métricas — CAVA Agente Comercial

Fecha: 2026-12-02
Alcance: que la pantalla **Métricas** muestre histórico persistido (no solo la
sesión en curso), con filtros de periodo, p95 y origen etiquetado.

## 1. Problema

`obtener_estadisticas()` agregaba únicamente lo que había en la sesión del
proceso. Al reiniciar el servidor, las tarjetas volvían a `—`, aunque la tabla
`memoria_episodica` ya guardaba cada ejecución desde antes.

Además, esa tabla mezclaba:

- ejecuciones de usuario real,
- suites de test,
- datos de demostración,
- filas antiguas con `latencia_ms = 0` (que en realidad significaba "sin dato",
  no "0 ms").

## 2. Cambios

### `data/schema.sql`
- `memoria_episodica.origen` (`chat` | `test` | `api` | `legado`).
- `memoria_episodica.trace_id` para enlazar con `logs/agente.log`.

### `src/rag/database.py`
- Migración idempotente (`ADD COLUMN IF NOT EXISTS`) y limpieza:
  `latencia_ms = 0` en filas legadas → `NULL` (no arrastra promedios).
- `registrar_memoria_episodica(..., origen, trace_id)`.
- Nuevas consultas:
  - `obtener_estadisticas_agente(agente, dias, incluir_test, incluir_legado)`
  - `obtener_metricas_por_agente(...)`
  - `obtener_resumen_metricas(...)`
  - `obtener_serie_temporal_agentes(...)`
  - `contar_origenes_metricas()`
- Filtro común `_filtro_metricas()`: excluye `origen='test'` salvo que se pida.

### `src/agent/core.py`
- `AgentState.origen`, acumulados del turno (`tokens_entrada_turno`,
  `tokens_salida_turno`, `llamadas_llm_turno`).
- `procesar_mensaje(..., origen="api")`; el chat pasa `origen="chat"`.
- La fila de `memoria_episodica` guarda la **latencia del turno completo**
  (antes solo la última llamada LLM) y los tokens acumulados de todas las
  llamadas del turno, más `trace_id`.

### `streamlit_app/components/metrics.py`
- Filtro de periodo: 24 h / 7 días / 30 días / todo el histórico.
- Toggle «Incluir pruebas» (por defecto excluye `origen='test'`).
- Resumen global: ejecuciones, latencia promedio, p95, tokens, tasa de éxito.
- Tarjetas por agente (grid 2×2 ecuánime) con ejecuciones, latencia, éxito,
  p95 y tokens.
- Gráfico de ejecuciones por día (histórico) y tabla comparativa.
- Aviso transparente cuando hay filas `legado` sin origen etiquetado.

### Origen de las ejecuciones
| Origen | Quién lo escribe |
| --- | --- |
| `chat` | Chat de Streamlit (usuario real) |
| `test` | `pytest`, E2E y benchmark |
| `api` | Uso programático directo |
| `legado` | Filas previas al etiquetado |

## 3. Resultado

- El histórico **sobrevive reinicios**: sale de DuckDB, no de memoria del proceso.
- Los tests automatizados ya no contaminan las métricas por defecto.
- `director_comercial` y otras filas legadas con latencia 0 muestran `—`
  en lugar de un falso `0 ms`.
- Serie temporal real por día y agente.

## 4. Verificación

- `pytest tests/`: **60/60** (se añadieron 4 tests de regresión de métricas).
- AppTest de Métricas: **0 excepciones, 0 errores**, 5 métricas, 1 dataframe;
  probados los cambios de periodo y el toggle de pruebas.
- Migración verificada: `origen` existe, filas legadas con latencia 0 → `NULL`,
  nuevas filas etiquetadas como `test` y `chat`/`api`.

## 5. Cómo usar

1. Abrir **Métricas** en la app.
2. Elegir periodo (por defecto, últimos 7 días).
3. Dejar «Incluir pruebas» desactivado para ver solo uso real.
4. Activar «Incluir pruebas» para diagnóstico de suites/benchmark.
