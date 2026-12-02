# FASE EP2.4 — Tools robustas con @tool de LangChain

**Fecha:** 01-dic-2026  
**Estado:** Completada  
**Commit:** `2ab187b` → `origin/main`

---

## 1. Qué se hizo

Se refactorizaron las 6 herramientas CRM para usar el decorador `@tool` de LangChain con docstrings estructurados, siguiendo el patrón de EXP 2 (TechStore tools contracts).

## 2. Archivos modificados

| Archivo | Cambio principal |
|---------|-----------------|
| `src/tools/consultar_lead.py` | `@tool`, docstring estructurado, historial_cliente + devoluciones_previas_90d en retorno |
| `src/tools/buscar_casos.py` | `@tool`, `lru_cache` para embeddings, docstring estructurado |
| `src/tools/validar_politica.py` | `@tool`, docstring estructurado, validación de entrada |
| `src/tools/notificar_cliente.py` | `@tool`, docstring estructurado, validación de entrada |
| `src/tools/generar_propuesta.py` | `@tool`, docstring estructurado, validación de entrada |
| `src/tools/actualizar_crm.py` | `@tool`, docstring estructurado, validación de entrada |
| `src/agent/core.py` | Usar `.func()` para invocar tools envueltas por `@tool` |
| `tests/test_tools.py` | Usar `.func()` en llamadas de tests |

## 3. Estructura de docstring de cada tool

Cada tool ahora documenta:
- **ENTRADA**: Parámetros y su propósito
- **SALIDA**: Estructura del diccionario de retorno
- **REGLA QUE ACTIVA**: Cuándo se dispara la herramienta

## 4. Mejoras clave

| Mejora | Descripción |
|--------|-------------|
| `@tool` decorator | Todas las tools son ahora `StructuredTool` de LangChain, descubribles por LLM |
| `lru_cache` en buscar_casos | Los embeddings no se recargan en cada búsqueda (cache de 1 entrada) |
| `historial_cliente` en consultar_lead | Campo listo para poblar desde memoria episódica (patrón EXP 2 `consultar_pedido`) |
| Validación de entrada | Cada tool valida campos requeridos antes de procesar |
| `.func()` en core.py | Llamada a la función original envuelta por `@tool` |

## 5. Verificación

| Prueba | Resultado |
|--------|-----------|
| 11 tests de tools | ✅ 11 passed |
| 6 tests de agente E2E | ✅ 6 passed |
| 10 tests de memoria | ✅ 9 passed, 1 fallo preexistente (no relacionado) |
| AppTest con `CAVA_TEST_MODE=false` | ✅ 0 excepciones |
| Commit + push | ✅ `2ab187b` en `origin/main` |

## 6. EP1 intacto

No se modificaron buscadores, contadores, colores de chips, ni cualquier otra funcionalidad del CRM.

---

## Próximo paso (Fase EP2.5)

UI del chat mejorada:
- Banner de decisión con colores por agente activo en `chat.py`
- Expander de trace/razonamiento con JSON completo
- Exportación a PDF de conversaciones (reportlab)
- Casos de ejemplo en sidebar
