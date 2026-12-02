# PLAN DETALLADO — EP2: Integración LLM Real (OpenRouter + Google Gemini)

**Proyecto:** CAVA Agente Comercial  
**Repositorio:** `C:\000 - aagencia-agentica-IA\cava-agente-comercial\`  
**Base:** EP1 entregado y cerrado (commit `4ca6db8`)  
**Insuntos:** `docs/ep2_insumo/01_analisis_exp2_techstore.md`, `02_analisis_exp1_ingenieria_ia.md`, `03_matriz_mejoras_ep2.md`  
**Estado:** Plan de ejecución listo para iniciar desarrollo  

---

## 1. Objetivo de EP2

Conectar el agente CAVA con **modelos LLM reales** en lugar de los `MockLLM` actuales, permitiendo que el orquestador, investigador, director comercial y redactor generen respuestas auténticas vía **OpenRouter** (proveedor primario) y **Google Gemini** (proveedor secundario para evaluación comparativa). El flujo actual de EP1 (frontend, dashboard, CRM, arquitectura base del agente) se mantiene intacto; EP2 solo **potencia, robustece y escala** la capa de inteligencia.

---

## 2. Alcance: qué SÍ y qué NO se toca de EP1

### ✅ Qué SÍ se potencia en EP2

| Área | Qué se hace |
|------|-------------|
| LLM | Activar `ChatOpenAI` → OpenRouter y `ChatGoogleGenerativeAI` → Gemini |
| Configuración | Crear `config/settings.py` con claves API, modelos por rol, umbrales de negocio |
| Verificación | Crear `scripts/verify_llm.py` para probar conexión antes de iniciar |
| Tokens y latencia | Medir valores reales (no hardcodeados a 0) en cada ejecución |
| Manejo de errores | Reintentos exponenciales, catch de 429/503, timeout |
| Salida estructurada | Reemplazar string matching por planner basado en reglas de negocio |
| Tools | Refactorizar con `@tool` de LangChain y docstrings estructurados |
| Memoria larga | Integrar `historial_cliente` dentro de `consultar_lead` |
| UI del chat | Agregar banner de decisión, trace expander, exportación a PDF |
| Pruebas | Ampliar tests con LLM real (mínimo 8 tests pasando) |
| Documentación | Crear `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md` |

### 🚫 Qué NO se toca de EP1 (protegido)

| Elemento | Razón |
|----------|-------|
| Colores de chips de etapa (verde/ámbar/gris) | Usuario prohibió explícitamente tocarlos |
| Contadores "X de N contactos/oportunidades/documentos" | Ya verificados y correctos |
| Barras de búsqueda arriba de filas en CRM | Ya verificadas y correctas |
| Clases únicas por tab (`.crm-row-contactos`, etc.) | Ya verificadas y correctas |
| Compact currency formatting `$X.XM` | Ya implementado y validado |
| Filtro de empresas de prueba ('test','pytest','demo','dummy','fixture') | Ya implementado |
| AppTest con 0 excepciones | Debe mantenerse |
| Buscadores en vivo (sin Enter, accent-insensitive) | Ya implementados y validados |

---

## 3. Proveedores de LLM: OpenRouter (primario) + Google Gemini (secundario)

### 3.1 ¿Por qué dos proveedores?

| Proveedor | Rol | Ventaja |
|-----------|-----|---------|
| **OpenRouter** | Primario | Agregador de decenas de modelos (Nemotron, Qwen, GLM, etc.) con una sola API compatible con OpenAI. Ya está configurado en `core.py` (`_crear_llm`). |
| **Google Gemini** | Secundario / evaluación | Permite comparar calidad de respuestas, latencia y costo entre proveedores. Útil para decidir qué modelo usar en cada rol del agente. |

### 3.2 Variables de entorno requeridas

En `.env` de `cava-agente-comercial/`:

```env
# OpenRouter (primario)
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
CAVA_TEST_MODE=false

# Google Gemini (secundario, para evaluación comparativa)
GOOGLE_API_KEY=AIzaSy...

# Modelo LLM por rol (OpenRouter)
# Cambiado a nvidia/nemotron-3.5-super-vl:free (01-dic-2026) solo para Orquestador y Director Comercial.
# Investigador, Redactor y Ligero se mantienen con sus modelos originales.
MODELO_LLM_POR_DEFECTO=nvidia/nemotron-3.5-super-vl:free

MODEL_ORQUESTADOR=
MODEL_INVESTIGADOR=z-ai/glm-5.3-flash
MODEL_DIRECTOR=
MODEL_REDACTOR=qwen/qwen3.7-flash
MODEL_LIGERO=nvidia/nemotron-3.5-lightning:free

# Modelo Gemini (opcional, para evaluación)
MODEL_GEMINI=gemini-3.5-flash-lite
```

> **Nota:** La `OPENROUTER_API_KEY` y `GOOGLE_API_KEY` deben agregarse manualmente al `.env`.
> Todos los roles usan `nvidia/nemotron-3.5-super-vl:free` por defecto.

---

## 4. Arquitectura objetivo de EP2

```
CAVA Agente Comercial — EP2
├── config/settings.py              ← NUEVO: configuración centralizada
├── scripts/verify_llm.py           ← NUEVO: verificación de conexión LLM
├── src/agent/core.py               ← MODIFICADO: LLM real, tokens, latencia, errores
├── src/agent/planner.py            ← MODIFICADO: reglas de negocio top-down
├── src/tools/*.py                  ← MODIFICADO: @tool, docstrings, memoria larga
├── src/rag/database.py             ← SIN CAMBIOS (DuckDB + VSS ya funciona)
├── src/rag/embeddings.py           ← SIN CAMBIOS (sentence-transformers ya funciona)
├── streamlit_app/components/chat.py← MODIFICADO: banner, trace, export PDF
├── streamlit_app/components/sidebar.py ← MODIFICADO: casos de ejemplo
├── tests/                          ← AMPLIADO: tests con LLM real
└── docs/                           ← NUEVO: alcance, tools, reglas
```

### Flujo híbrido (determinístico + LLM)

```python
# Patrón de EXP 2 (TechStore) aplicado a CAVA
def procesar_mensaje(mensaje, lead_id=None, oportunidad_id=None):
    # 1. Triage determinístico (sin LLM): reglas de autonomía Green/Yellow/Red
    # 2. LLM real para razonamiento abierto y generación de texto
    # 3. Resultado trazable: qué tool se usó, qué modelo, cuántos tokens, cuánto tardó
```

---

## 5. Plan de implementación por fases

### Fase EP2.1 — Configuración y verificación (Días 1-2)

| Tarea | Descripción | Archivo | Prioridad |
|-------|-------------|---------|-----------|
| F1.1 | Crear `config/settings.py` con OPENROUTER_API_KEY, GOOGLE_API_KEY, modelos por rol, umbrales de negocio | `config/settings.py` (nuevo) | Crítica |
| F1.2 | Crear `scripts/verify_llm.py` con 3 reintentos, timeout, manejo 429/503, verificación OpenRouter + Gemini | `scripts/verify_llm.py` (nuevo) | Crítica |
| F1.3 | Ejecutar `verify_llm.py` y confirmar respuesta de ambos proveedores | — | Crítica |
| F1.4 | Crear `.env.example` (sin claves reales) | `.env.example` (nuevo) | Media |
| F1.5 | Verificar que `CAVA_TEST_MODE=false` no rompe AppTest (servidor detenido) | `app.py` | Alta |

**Criterio de aceptación F1:** `python scripts/verify_llm.py` imprime respuesta de OpenRouter y Gemini. AppTest sigue pasando con 0 excepciones.

---

### Fase EP2.2 — LLM real en el agente (Días 3-5)

| Tarea | Descripción | Archivo | Prioridad |
|-------|-------------|---------|-----------|
| F2.1 | Cambiar `test_mode` default: leer solo de `CAVA_TEST_MODE` env var (sin hardcodear `True`) | `src/agent/core.py` | Crítica |
| F2.2 | Refactorizar `_crear_llm` para leer modelo de `config/settings.py` | `src/agent/core.py` | Crítica |
| F2.3 | Implementar extracción real de tokens desde `respuesta.usage_metadata` | `src/agent/core.py` | Crítica |
| F2.4 | Medir latencia con `datetime.now()` antes/después de cada `.invoke()` | `src/agent/core.py` | Crítica |
| F2.5 | Agregar manejo de errores de OpenRouter: reintentos exponenciales (3 intentos), catch de `openai.APIError`, timeout 60s | `src/agent/core.py` | Alta |
| F2.6 | Agregar fallback: si no hay `OPENROUTER_API_KEY` válida, usar `MockLLM` automáticamente con mensaje claro | `src/agent/core.py` | Alta |

**Criterio de aceptación F2:** `agente.obtener_estadisticas()` muestra `total_tokens_entrada > 0`, `total_tokens_salida > 0`, `latencia_promedio_ms > 0` después de ejecutar un mensaje con `CAVA_TEST_MODE=false`.

---

### Fase EP2.3 — Planner basado en reglas de negocio (Días 6-8)

| Tarea | Descripción | Archivo | Prioridad |
|-------|-------------|---------|-----------|
| F3.1 | Crear `Planner` para CAVA que decida qué sub-agente activar basado en reglas de negocio (intención del mensaje) | `src/agent/planner.py` | Alta |
| F3.2 | Reemplazar string matching (`"investig" in resp_lower`) por planner basado en reglas | `src/agent/core.py` | Alta |
| F3.3 | Mantener string matching como fallback si el planner no encuentra coincidencia | `src/agent/core.py` | Media |
| F3.4 | Integrar estrategia jerárquica de planificación (de EXP 1) para objetivos complejos | `src/agent/planner.py` | Media |

**Criterio de aceptación F3:** El agente decide correctamente qué sub-agente activar (investigador, director_comercial, redactor) basado en el mensaje del usuario, sin depender de string matching frágil.

---

### Fase EP2.4 — Tools robustas y memoria larga (Días 9-11)

| Tarea | Descripción | Archivo | Prioridad |
|-------|-------------|---------|-----------|
| F4.1 | Refactorizar 6 tools de CAVA con decorador `@tool` de LangChain y docstrings estructurados (entrada → salida → regla que activa) | `src/tools/*.py` | Alta |
| F4.2 | Agregar `historial_cliente` y `devoluciones_previas_90d` dentro de `consultar_lead` (patrón de EXP 2 `consultar_pedido`) | `src/tools/consultar_lead.py` | Alta |
| F4.3 | Agregar `lru_cache` en `buscar_casos` para no recargar embeddings/Chroma en cada búsqueda | `src/tools/buscar_casos.py` | Media |
| F4.4 | Agregar validación de entrada en tools (no inyección SQL, comandos peligrosos) | `src/tools/*.py` | Media |

**Criterio de aceptación F4:** Todas las tools funcionan con `@tool`, devuelven datos estructurados, y `consultar_lead` incluye historial del cliente.

---

### Fase EP2.5 — UI del chat mejorada (Días 12-14)

| Tarea | Descripción | Archivo | Prioridad |
|-------|-------------|---------|-----------|
| F5.1 | Agregar banner de decisión con colores por agente activo (orquestador=verde, investigador=azul, director=ámbar, redactor=morado) | `streamlit_app/components/chat.py` | Media |
| F5.2 | Agregar expander de trace/razonamiento con JSON completo de la ejecución | `streamlit_app/components/chat.py` | Media |
| F5.3 | Agregar exportación a PDF de conversaciones (reportlab, patrón de `export_reportes.py` de EXP 2) | Nuevo módulo + `chat.py` | Media |
| F5.4 | Agregar casos de ejemplo en sidebar (como TechStore: PED-001, PED-015, PED-022 → equivalentes CAVA) | `streamlit_app/components/sidebar.py` | Baja |

**Criterio de aceptación F5:** El chat muestra banner de decisión, expander de trace, y permite descargar PDF de la conversación.

---

### Fase EP2.6 — Pruebas y documentación (Días 15-17)

| Tarea | Descripción | Archivo | Prioridad |
|-------|-------------|---------|-----------|
| F6.1 | Ampliar `tests/` con tests que usen `CAVA_TEST_MODE=false` y verifiquen LLM real | `tests/` | Alta |
| F6.2 | Crear `docs/alcance.md` (qué SÍ y qué NO hace el agente CAVA) | `docs/alcance.md` (nuevo) | Media |
| F6.3 | Crear `docs/tools.md` (contratos de las 6 tools: entrada → salida → regla que activa) | `docs/tools.md` (nuevo) | Media |
| F6.4 | Crear `docs/reglas.md` (reglas de autonomía Green/Yellow/Red ya definidas en `actualizar_crm.py`) | `docs/reglas.md` (nuevo) | Media |
| F6.5 | Ejecutar AppTest con `CAVA_TEST_MODE=false`: 0 excepciones | — | Crítica |
| F6.6 | Ejecutar Playwright: verificar que el chat responde con LLM real (no Mock) | — | Alta |
| F6.7 | Commit + push a `main` | — | Crítica |

**Criterio de aceptación F6:** Todos los tests pasan. AppTest 0 excepciones. Chat responde con LLM real en vivo. Documentación creada.

---

## 6. Matriz de decisiones: qué modelo usar en cada rol

| Rol | Modelo OpenRouter (primario) | Modelo Gemini (secundario/evaluación) | Criterio de selección |
|-----|------------------------------|---------------------------------------|----------------------|
| Orquestador | `nvidia/nemotron-3.5-super-vl:free` | `gemini-3.5-flash-lite` | Razonamiento complejo, coordinación |
| Investigador | `z-ai/glm-5.3-flash` | `gemini-3.5-flash-lite` | Extracción de entidades, JSON estructurado |
| Director Comercial | `nvidia/nemotron-3.5-super-vl:free` | `gemini-3.5-flash-lite` | Decisiones de negocio, autonomía |
| Redactor | `qwen/qwen3.7-flash` | `gemini-3.5-flash-lite` | Generación de propuestas, emails |
| Ligero (clasificación) | `nvidia/nemotron-3.5-lightning:free` | `gemini-3.5-flash-lite` | Detección de intención rápida |

**Evaluación comparativa:** Durante EP2 se ejecutarán los mismos mensajes con ambos proveedores y se comparará:
- Calidad de respuesta (JSON válido, relevancia)
- Latencia (ms)
- Tokens usados (entrada/salida)
- Costo estimado

Esto permite decidir qué proveedor usar en producción final.

---

## 7. Riesgos y mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|--------------|---------|------------|
| `OPENROUTER_API_KEY` inválida o sin cuota | Media | Alto | Fallback a `MockLLM` con mensaje claro. `verify_llm.py` falla temprano. |
| `GOOGLE_API_KEY` inválida | Media | Medio | Gemini es secundario; si falla, se usa solo OpenRouter. |
| Rate limit 429 de OpenRouter | Media | Medio | Reintentos exponenciales (3 intentos) en `verify_llm.py` y en `_crear_llm`. |
| DuckDB file lock durante AppTest | Baja | Alto | Detener servidor antes de AppTest. |
| Cambio de `test_mode` default rompe algo | Baja | Medio | Fallback automático a `MockLLM` si no hay API key válida. |
| Romper colores de chips de etapa | Baja | Alto (usuario prohibido) | No tocar CSS de chips. Solo agregar nuevos elementos UI. |

---

## 8. Definition of Done (DoD) para EP2

- [ ] `config/settings.py` creado con `OPENROUTER_API_KEY`, `GOOGLE_API_KEY`, modelos por rol, umbrales de negocio
- [ ] `scripts/verify_llm.py` ejecuta y obtiene respuesta de OpenRouter y Gemini
- [ ] `CAVA_TEST_MODE=false` activa LLM real en `CAVAAgent`
- [ ] Tokens y latencia reales > 0 en `obtener_estadisticas()`
- [ ] Manejo de errores de OpenRouter (reintentos, 429, 503, timeout)
- [ ] Fallback a `MockLLM` si no hay API key válida
- [ ] 6 tools de CAVA con `@tool` y docstrings estructurados
- [ ] `consultar_lead` incluye `historial_cliente` y `devoluciones_previas_90d`
- [ ] `lru_cache` en `buscar_casos`
- [ ] Planner basado en reglas reemplaza string matching (con fallback)
- [ ] Chat muestra banner de decisión y trace expander
- [ ] Exportación a PDF de conversaciones funciona
- [ ] Casos de ejemplo en sidebar
- [ ] Tests ampliados con LLM real (mínimo 8 tests pasando)
- [ ] AppTest con `CAVA_TEST_MODE=false`: 0 excepciones
- [ ] Playwright: chat responde con LLM real (no Mock)
- [ ] `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md` creados
- [ ] EP1 intacto: buscadores CRM, contadores, colores de chips sin cambios
- [ ] Commit + push a `main`

---

## 9. Próximo paso inmediato

Iniciar **Fase EP2.1**:

1. Crear `config/settings.py` basado en el patrón de EXP 2 (`config/settings.py`)
2. Crear `scripts/verify_llm.py` basado en el patrón de EXP 2 (`scripts/verify_llm.py`)
3. Ejecutar `verify_llm.py` para confirmar que OpenRouter y Gemini responden con las API keys configuradas

¿Quieres que comience con la Fase EP2.1 ahora?
