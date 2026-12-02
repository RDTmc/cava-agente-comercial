# MATRIZ DE MEJORAS Y HALLAZGOS — EP2

**Propósito:** Definir qué aplicar de EXP 1 y EXP 2 a EP2 (integración OpenRouter / LLM real) en CAVA Agente Comercial, sin romper EP1, sino potenciando, robusteciendo y escalando.

**Principio rector:** EP2 no reemplaza EP1. EP1 (frontend CRM + Dashboard + arquitectura base del agente) se mantiene intacto. EP2 añade la capa de LLM real, observabilidad, robustez y escalabilidad.

---

## 1. Estado actual de CAVA (EP1 entregado)

| Componente | Estado | Observación |
|------------|--------|-------------|
| `src/agent/core.py` | LangGraph con 4 sub-agentes + MockLLM | `test_mode=True` por defecto. `_crear_llm` ya existe pero no se activa. |
| `src/agent/planner.py` | Planes predefinidos por tipo de tarea | No usa reglas de negocio dinámicas. String matching para detectar intención. |
| `src/tools/` | 6 tools CRM | Funcionan bien. No usan `@tool` de LangChain con docstrings estructurados. |
| `src/rag/database.py` | DuckDB + VSS | Funciona. Memoria episódica y semántica implementadas. |
| `src/rag/embeddings.py` | sentence-transformers local | Funciona para RAG. |
| `streamlit_app/components/chat.py` | Chat estilo Linear.app | Funciona con MockLLM. Sin trace, sin banner de decisión, sin export PDF. |
| `streamlit_app/app.py` | Navegación con 4 páginas | Funciona. `CAVA_TEST_MODE` leído de env pero default `True`. |
| Tests | `tests/test_agent.py` (5 tests E2E) | Solo con `test_mode=True`. No prueban LLM real. |

---

## 2. Matriz de mejoras — qué aplicar, de dónde, y cómo

### 2.1 De EXP 2 (TechStore) → CAVA EP2

| # | Elemento EXP 2 | Qué aplicar en CAVA | Archivo CAVA a modificar | Prioridad |
|---|---------------|---------------------|--------------------------|-----------|
| M1 | `config/settings.py` centralizado | Crear con `OPENROUTER_API_KEY`, modelos por rol, umbrales de negocio | `cava-agente-comercial/config/settings.py` (nuevo) | Crítica |
| M2 | `scripts/verify_llm.py` | Script para verificar OpenRouter con 3 reintentos, timeout, manejo 429/503 | `cava-agente-comercial/scripts/verify_llm.py` (nuevo) | Crítica |
| M3 | Tools con `@tool` + docstrings estructurados | Refactorizar 6 tools de CAVA con decorador `@tool` y docstrings que describan entrada/salida | `src/tools/*.py` | Alta |
| M4 | Integración memoria larga en `consultar_lead` | Agregar `historial_cliente` y `devoluciones_previas_90d` dentro de `consultar_lead` (como TechStore hace en `consultar_pedido`) | `src/tools/consultar_lead.py` | Alta |
| M5 | Planner con reglas top-down | Crear `Planner` para CAVA que decida sub-agente basado en reglas de negocio, reemplazar string matching | `src/agent/planner.py` | Alta |
| M6 | Flujo híbrido (determinístico + LLM) | Mantener LangGraph pero agregar flujo determinístico para reglas de autonomía Green/Yellow/Red | `src/agent/core.py` | Alta |
| M7 | Banner de decisión + trace expander en UI | Agregar a `chat.py`: banner con color por agente activo, expander con trace/razonamiento JSON | `streamlit_app/components/chat.py` | Media |
| M8 | Exportación a PDF de conversaciones | Agregar `export_reportes.py` basado en reportlab, descargar PDF de interacción | `streamlit_app/components/chat.py` + nuevo módulo | Media |
| M9 | Tests por tool / planner / E2E con LLM real | Ampliar `tests/` con tests que usen `CAVA_TEST_MODE=false` y verifiquen LLM real | `tests/` | Alta |
| M10 | `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md` | Crear documentación de alcance, contratos de tools y reglas de autonomía | `docs/` | Media |
| M11 | `lru_cache` en `buscar_casos` | Agregar cache para no recargar embeddings/Chroma en cada búsqueda | `src/tools/buscar_casos.py` | Media |
| M12 | Casos de ejemplo en sidebar | Agregar sidebar con casos de ejemplo (como TechStore) | `streamlit_app/components/sidebar.py` | Baja |

### 2.2 De EXP 1 (Ingeniería de IA) → CAVA EP2

| # | Elemento EXP 1 | Qué aplicar en CAVA | Archivo CAVA a modificar | Prioridad |
|---|---------------|---------------------|--------------------------|-----------|
| M13 | Estrategias de planificación (jerárquica, reactiva, goal-oriented) | Enriquecer `src/agent/planner.py` con estas estrategias | `src/agent/planner.py` | Media |
| M14 | Orquestación CrewAI (tarea con contexto de tarea previa) | Mejorar flujo investigador → redactor: el redactor recibe output estructurado del investigador | `src/agent/core.py` | Media |
| M15 | Arquitectura documentada en cada archivo | Agregar comentarios de arquitectura (componentes, flujo, responsabilidades) al final de cada módulo | Todos los `.py` de `src/` | Baja |
| M16 | Observabilidad con logging + time | Medir latencia y tokens reales en cada llamada al LLM, loggear con `logging.info` | `src/agent/core.py` | Crítica |
| M17 | Trazabilidad con logging a archivo | Agregar logging a archivo adicional a DuckDB `memoria_episodica` | `src/agent/core.py` | Media |
| M18 | Seguridad (validación de entrada) | Agregar validación de entrada en tools (no inyección SQL, comandos peligrosos) | `src/tools/*.py` | Media |
| M19 | Escalabilidad (componentes pequeños, logs) | Mantener modularidad, agregar métricas de recursos | `src/agent/core.py` + `config/settings.py` | Media |

---

## 3. Hallazgos de mejora específicos (no romper EP1)

### 3.1 Mejoras que NO rompen EP1 (aditivas)

Estas mejoras se agregan sin modificar lo que ya funciona en EP1:

| Mejora | Dónde se agrega | Qué no se toca |
|--------|-----------------|----------------|
| `config/settings.py` | Nuevo archivo | Nada de EP1 |
| `scripts/verify_llm.py` | Nuevo archivo | Nada de EP1 |
| `@tool` decorador en tools | Agregar import y decorador | Lógica interna de las tools se mantiene |
| `historial_cliente` en `consultar_lead` | Agregar campos al dict de retorno | Campos existentes se mantienen |
| Planner con reglas | Extender `planner.py` | `crear_plan_*` existentes se mantienen |
| Logging de latencia/tokens | Agregar en `_nodo_guardar_memoria` | `_json_serializable` y memoria existente se mantienen |
| Banner de decisión en chat | Agregar CSS/HTML en `chat.py` | Badges existentes se mantienen |
| Export PDF | Nuevo módulo `export_reportes.py` | Nada del chat actual se toca |
| Tests con LLM real | Nuevo archivo de tests | Tests existentes con MockLLM se mantienen |

### 3.2 Mejoras que requieren cuidado (modifican EP1)

| Mejora | Riesgo | Mitigación |
|--------|--------|------------|
| Cambiar `test_mode` default de `True` a `False` | Si no hay `OPENROUTER_API_KEY`, la app falla | Mantener fallback a MockLLM si no hay API key |
| Reemplazar string matching por planner basado en reglas | Podría cambiar el comportamiento de detección de intención | Mantener ambos: planner primero, string matching como fallback |
| Agregar `historial_cliente` a `consultar_lead` | Cambia el schema de retorno | Los consumidores existentes siguen funcionando (campos nuevos son opcionales) |

### 3.3 Qué NO se debe tocar de EP1

| Elemento | Razón |
|----------|-------|
| Colores de chips de etapa (verde/ámbar/gris) | Usuario prohibió explícitamente tocarlos |
| Contadores "X de N" en buscadores CRM | Ya verificados y correctos |
| Barras de búsqueda arriba de filas | Ya verificadas y correctas |
| Clases únicas por tab (`.crm-row-contactos`, etc.) | Ya verificadas y correctas |
| Compact currency formatting `$X.XM` | Ya implementado y validado |
| Filtro de empresas de prueba ('test','pytest',etc.) | Ya implementado |
| AppTest con 0 excepciones | Debe mantenerse |

---

## 4. Plan de implementación por fases (EP2)

### Fase EP2.1 — Configuración y verificación (Semana 1)

1. Crear `config/settings.py` con configuración OpenRouter
2. Crear `scripts/verify_llm.py` y ejecutar para verificar conexión
3. Agregar `.env.example` (sin la API key real)
4. Verificar que `CAVA_TEST_MODE=false` no rompe AppTest

**Criterio de aceptación:** `python scripts/verify_llm.py` imprime respuesta de OpenRouter. AppTest sigue pasando con 0 excepciones.

### Fase EP2.2 — LLM real en el agente (Semana 1-2)

1. Cambiar `test_mode` default para leer solo de env var
2. Refactorizar `_crear_llm` para leer de `config/settings.py`
3. Implementar extracción real de tokens y latencia
4. Agregar manejo de errores de OpenRouter (reintentos, 429, 503)
5. Medir latencia con `datetime.now()` antes/después de `.invoke()`

**Criterio de aceptación:** `agente.obtener_estadisticas()` muestra tokens > 0 y latencia > 0 después de ejecutar un mensaje.

### Fase EP2.3 — Planner basado en reglas (Semana 2)

1. Crear `Planner` con reglas de negocio para decidir sub-agente
2. Reemplazar string matching (`"investig" in resp_lower`) por planner
3. Mantener string matching como fallback

**Criterio de aceptación:** El agente decide correctamente qué sub-agente activar basado en el mensaje del usuario.

### Fase EP2.4 — Tools robustas y memoria (Semana 2-3)

1. Refactorizar 6 tools con `@tool` y docstrings
2. Agregar `historial_cliente` a `consultar_lead`
3. Agregar `lru_cache` a `buscar_casos`
4. Agregar validación de entrada en tools

**Criterio de aceptación:** Todas las tools funcionan con `@tool` y devuelven datos estructurados.

### Fase EP2.5 — UI mejorada (Semana 3)

1. Agregar banner de decisión con colores por agente en `chat.py`
2. Agregar expander de trace/razonamiento
3. Agregar exportación a PDF
4. Agregar casos de ejemplo en sidebar

**Criterio de aceptación:** El chat muestra banner de decisión, trace, y permite exportar PDF.

### Fase EP2.6 — Pruebas y documentación (Semana 3-4)

1. Ampliar tests con LLM real
2. Crear `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md`
3. Ejecutar AppTest con `CAVA_TEST_MODE=false`
4. Ejecutar Playwright para verificar chat en vivo
5. Commit + push

**Criterio de aceptación:** Todos los tests pasan. AppTest 0 excepciones. Chat responde con LLM real.

---

## 5. Riesgos y mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|--------------|---------|------------|
| `OPENROUTER_API_KEY` inválida o sin cuota | Media | Alto | Fallback a MockLLM con mensaje claro. `verify_llm.py` falla temprano. |
| Rate limit 429 de OpenRouter | Media | Medio | Reintentos exponenciales (3 intentos) en `verify_llm.py` y en `_crear_llm`. |
| DuckDB file lock durante AppTest | Baja | Alto | Detener servidor antes de AppTest. Usar puerto diferente para tests. |
| Cambio de `test_mode` default rompe algo | Baja | Medio | Mantener fallback: si no hay API key, usar MockLLM automáticamente. |
| Romper colores de chips | Baja | Alto (usuario prohibido) | No tocar CSS de chips. Solo agregar nuevos elementos UI. |

---

## 6. Definition of Done (DoD) para EP2

- [ ] `config/settings.py` creado con todos los parámetros de OpenRouter
- [ ] `scripts/verify_llm.py` ejecuta y obtiene respuesta de OpenRouter
- [ ] `CAVA_TEST_MODE=false` activa LLM real en `CAVAAgent`
- [ ] Tokens y latencia reales > 0 en `obtener_estadisticas()`
- [ ] Manejo de errores de OpenRouter (reintentos, 429, 503)
- [ ] 6 tools de CAVA con `@tool` y docstrings estructurados
- [ ] `consultar_lead` incluye `historial_cliente` y `devoluciones_previas_90d`
- [ ] Planner basado en reglas reemplaza string matching
- [ ] Chat muestra banner de decisión y trace expander
- [ ] Exportación a PDF de conversaciones funciona
- [ ] Tests ampliados con LLM real (mínimo 8 tests pasando)
- [ ] AppTest con `CAVA_TEST_MODE=false`: 0 excepciones
- [ ] Playwright: chat responde con LLM real (no Mock)
- [ ] `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md` creados
- [ ] Commit + push a `main`
- [ ] EP1 intacto: buscadores CRM, contadores, colores de chips sin cambios
