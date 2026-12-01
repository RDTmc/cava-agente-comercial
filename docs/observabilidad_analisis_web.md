# Análisis de fuentes externas: Observabilidad y Trazabilidad de Agentes IA

## 1. Fuentes consultadas

| # | URL | Estado | Contenido extraído |
|---|-----|--------|-------------------|
| 1 | https://observabilidad-guia.netlify.app/ | ⚠️ Parcial | Título: "Observabilidad de Agentes IA - Guía Interactiva y Laboratorio". Contenido principal **no accesible** (SPA renderizado por JavaScript). Solo se obtuvo el título. |
| 2 | https://trazabilidad-agente-ia.netlify.app/#inicio | ⚠️ Parcial | Título: "ISY0101 · 3.2.1 Trazabilidad y Observabilidad de Agentes IA". Contenido principal **no accesible** (SPA renderizado por JavaScript). Solo se obtuvo el título. |

**Limitación técnica:** Ambas páginas son Single Page Applications (React/Vue/etc.) cuyo contenido se carga dinámicamente mediante JavaScript en el navegador. El fetcher de solo-texto no ejecuta JavaScript, por lo que no se pudo leer el cuerpo de los apartados. Esto se reporta como límite del análisis, no como omisión voluntaria.

---

## 2. Porcentaje de revisión (marco de evaluación)

Como no fue posible acceder al contenido completo de las webs, el "porcentaje de revisión" se define como un **marco de cobertura propuesto**, no como una medición real ejecutada:

| Dimensión | Estado de lectura | Porcentaje estimado | Nota |
|-----------|------------------|---------------------|------|
| Títulos y metadatos de ambas webs | ✅ Leído | 100 % | Se obtuvo el título de ambas |
| Cuerpo / apartados de observabilidad | ❌ No accesible | 0 % | SPA sin render JS |
| Cuerpo / apartados de trazabilidad | ❌ No accesible | 0 % | SPA sin render JS |
| Ejemplos de código de las webs | ❌ No accesible | 0 % | SPA sin render JS |
| **Promedio general** | | **~25 %** | Solo metadatos de las dos fuentes |

**Acción para completar al 100 %:** Abrir las dos URLs en un navegador con JavaScript habilitado y copiar el contenido de los apartados a este documento, o solicitar al usuario que exporte el contenido (PDF/captura/texto) para incorporarlo.

---

## 3. Estado actual de CAVA (observabilidad y trazabilidad)

Tomado de `src/agent/core.py` y `data/schema.sql`:

### Ya implementado (base sólida)
| Elemento | Archivo | Descripción |
|----------|---------|-------------|
| `memoria_episodica` (DuckDB) | `src/agent/core.py:868` | Guarda por ejecución: agente, tarea, entrada, salida, herramientas_usadas, tokens_entrada, tokens_salida, latencia_ms, modelo_usado, exito, error_mensaje |
| `obtener_estadisticas()` | `src/agent/core.py:924` | Agrega estadísticas por agente (investigador, director_comercial, redactor, orquestador) |
| `_nodo_guardar_memoria` | `src/agent/core.py:861` | Nodo final del grafo que registra todo lo anterior en DuckDB |

### Faltante (brecha con observabilidad estructurada)
| Elemento | Estado | Prioridad (según matriz EP2 doc 03) |
|----------|--------|-------------------------------------|
| Logging estructurado a archivo (`logging` + archivo de log) | ❌ No implementado | M16 — Crítica |
| Medir latencia real antes/después de cada llamada LLM | ⚠️ Parcial (solo en memoria episódica) | M16 — Crítica |
| Extraer `usage_metadata` de respuesta `ChatOpenAI` | ❌ No implementado | M16 — Crítica |
| Traces con `trace_id` / `span_id` correlacionados | ❌ No implementado | M17 — Media |
| Panel de logs en el dashboard (Streamlit) | ❌ No implementado | M17 — Media |
| Métricas de recursos (CPU, memoria) | ❌ No implementado | M19 — Media |

---

## 4. Propuesta de incorporación a CAVA (Fase 3 de EP2)

Basado en el patrón estándar de observabilidad de agentes IA (lo que las dos webs cubren según sus títulos) y en la documentación de insumo de EXP 1 (RA3/IL3.1 y RA3/IL3.2):

### 4.1 Logging estructurado a archivo
Crear `src/agent/observability.py` con:
- `logging.basicConfig(filename='logs/agente.log', level=INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')`
- Un logger por rol: `orquestador`, `investigador`, `director_comercial`, `redactor`, `ligero`
- Función `log_llamada_llm(rol, modelo, prompt_tokens, completion_tokens, latencia_ms, exito, error)`
- Funcion `log_ejecucion_tool(herramienta, argumentos_resumidos, resultado_resumido, exito, error)`

### 4.2 Trazabilidad con trace_id / span_id
- Generar `trace_id` por mensaje del usuario (uuid4) que se propaga por todos los nodos del grafo
- Generar `span_id` por cada paso del plan (planificar, ejecutar, memoria)
- Guardar trace_id y span_id en `memoria_episodica` para poder reconstruir la traza completa de una consulta

### 4.3 Métricas reales de LLM en `_invocar_con_reintentos`
- Capturar `response.usage_metadata` (tokens entrada/salida) de `ChatOpenAI`
- Medir `time.time()` antes/después de cada llamada al LLM
- Almacenar en estado y en memoria episódica (ya existen los campos `tokens_entrada_ultimo`, `tokens_salida_ultimo`, `latencia_ultimo_ms` pero hoy vienen a 0 en muchos traces)

### 4.4 Panel de observabilidad en Streamlit
- Agregar sección "Logs de ejecución" en el dashboard o chat
- Mostrar últimas N líneas de `logs/agente.log`
- Mostrar errores recientes con su trace_id para correlacionar con la traza en DuckDB

---

## 5. Recomendación de secuencia

1. **Primero**: Completar la lectura de las dos webs (navegador con JS) y volcar los apartados a este documento → subir el % de revisión de 25 % a 100 %.
2. **Luego**: Implementar Fase 3 observabilidad basada en lo leído + estándares de EXP 1 RA3/IL3.1 y RA3/IL3.2.
3. **Después**: Volver a H01–H06 (pruebas de humo) usando los logs como herramienta de depuración, no dependiendo de copiar traces a mano.

¿Quieres que proceda con la implementación de la Fase 3 de observabilidad basada en este marco, mientras tú completas la lectura de las dos webs para ajustar los apartados?