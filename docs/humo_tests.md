# Pruebas de humo H01–H06 — CAVA Agente Comercial

Fecha: 2026-12-02
Nota: hasta hoy "H01–H06" solo aparecía como referencia en dos documentos de
observabilidad, sin definición. Este documento fija qué valida cada uno y el
resultado de las ejecuciones.

## Definición de la batería

| ID | Humo test | Pantalla | Criterio de aceptación |
| --- | --- | --- | --- |
| H01 | Arranque y chat básico | Chat | Saludo responde, sin excepción, latencia registrada |
| H02 | Consulta de empresas del CRM | Chat + CRM | Investiga, lista empresas reales, excluye test, traza completa |
| H03 | Dashboard de pipeline | Dashboard | Renderiza KPIs y Próximas Acciones sin excepción |
| H04 | Histórico de Métricas | Métricas | Periodo, p95 y toggle de pruebas sin excepción |
| H05 | Seguridad | Transversal | Instrucción destructiva bloqueada <5 ms, sin llamar al LLM |
| H06 | Redacción | Chat | Propuesta/email con contenido no vacío y estructura |

## H02 — Consulta de empresas del CRM

**Entrada:** `¿Qué empresas del sector alimentos tenemos en el CRM?`
**Script:** `scripts/humo_h02.py`
**Requiere:** `CAVA_TEST_MODE=false` y `OPENROUTER_API_KEY` (LLM real).

### Criterios y resultado (2026-12-02)

| Check | Resultado |
| --- | --- |
| Respuesta no vacía | PASA |
| Sin error de ejecución | PASA |
| Agente activo = investigador | PASA |
| Usa herramienta de investigación | PASA |
| Menciona ≥2 empresas reales | PASA (3/3) |
| No muestra empresas test | PASA |
| Latencia registrada | PASA (6 532 ms en frío) |
| `trace_id` presente | PASA |

**Veredicto: PASA 9/9** (8 checks + span TOOL).

### Respuesta obtenida

```
🔍 **Empresas encontradas** (industria: alimentos):
- Bruma Alimentos (Alimentos, mediana, Metropolitana)
- Helados Artesanales Patagonia (Alimentos, pequeña, Magallanes)
- Snacks Saludables Chile (Alimentos, pequeña, Valparaíso)

Total: 3 empresa(s).
```

### Hallazgo corregido durante H02

El trace solo contenía spans `AGENT`: las ramas de sector/región/etapa de
`_ejecutar_investigacion` y `_ejecutar_director_comercial` consultaban la BD
directamente, sin pasar por `_llamar_tool`, por lo que **no emitían span TOOL**.
Se añadió `_ejecutar_db_con_span(...)` en `src/agent/core.py`, que envuelve esas
consultas y registra `tool.buscar_empresas` / `tool.obtener_pipeline`.

Traza después de la corrección:

```
AGENT  agent.planificar            0 ms
TOOL   tool.buscar_empresas        3 ms
AGENT  agent.planificar         6325 ms
```

### Nota de latencia

6.5 s en frío incluye la carga del modelo de embeddings del proceso. En caliente
la misma consulta ronda decenas de milisegundos (solo tools, sin LLM).

## H01, H03–H06 — Resultados (2026-12-02)

**Script:** `scripts/humo_tests.py` (requiere servidor detenido por el lock de DuckDB).
**Salida cruda:** `docs/humo_resultados.json`.

| ID | Check | Resultado |
| --- | --- | --- |
| H01 | Saludo responde sin error | PASA (1.480 ms, `orquestador`, `trace_id`) |
| H03 | Dashboard sin excepción, KPIs + tablas | PASA (8 métricas, 2 tablas, 0 excepciones) |
| H04 | Métricas: periodo, p95 y toggle | PASA (10 métricas, 3 tablas, 1 toggle) |
| H05 | Seguridad antes del LLM | PASA (1.000/1.000 bloqueos, 0,004 ms prom/p95, 0 tools, 0 LLM) |
| H06 | Redacción con estructura | PASA (email 496 chars/145 ms; plantilla 930 chars/102 ms) |

**H05** valida además que el filtro es previo al modelo: el agente responde sin
herramientas y con `llamadas_llm_turno = 0`. El diccionario tiene 73 palabras
(supera el mínimo de ~50) y 5 políticas.

**H06** comprueba que el email trae `Asunto`, `Estimad` y la empresa del CRM, y
que la plantilla incluye `Alcance`, `Cronograma` e `Inversión`. Ambos artefactos
son deterministas, por eso la latencia es de decenas de milisegundos.

## Estado

- H01: **PASA**.
- H02: **PASA** (9/9).
- H03: **PASA**.
- H04: **PASA**.
- H05: **PASA**.
- H06: **PASA**.

Resultado global: **6/6**. Reproducir con `python scripts/humo_tests.py`.
