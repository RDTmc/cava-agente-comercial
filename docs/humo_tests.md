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

## Estado

- H02: **PASA**.
- H01, H03, H04, H05, H06: pendientes de ejecución.
