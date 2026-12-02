# FASE EP2.1 — Configuración y verificación de LLM real

**Fecha:** 01-dic-2026  
**Estado:** Completada  
**Repositorio:** `cava-agente-comercial` (commit pendiente)

---

## 1. Qué se hizo

Se configuró la infraestructura para conectar el agente CAVA con proveedores LLM reales (OpenRouter y Google Gemini), dejando EP1 intacto.

## 2. Archivos creados

| Archivo | Propósito |
|---------|-----------|
| `config/__init__.py` | Paquete de configuración |
| `config/settings.py` | Config centralizada: API keys, modelos por rol, umbrales de negocio |
| `scripts/verify_llm.py` | Verificación de conexión a OpenRouter + Gemini con 3 reintentos |
| `.env.example` | Plantilla de variables de entorno |
| `.env` | Variables de entorno (editadas por el usuario con claves reales) |

## 3. Configuración de modelos LLM

| Rol | Modelo OpenRouter | Modelo Gemini |
|-----|-------------------|---------------|
| Orquestador | `nvidia/nemotron-3.5-super-vl:free` | — |
| Investigador | `z-ai/glm-5.3-flash` | `gemini-3.5-flash-lite` |
| Director Comercial | `nvidia/nemotron-3.5-super-vl:free` | — |
| Redactor | `qwen/qwen3.7-flash` | `gemini-3.5-flash-lite` |
| Ligero | `nvidia/nemotron-3.5-lightning:free` | — |

**Nota:** Solo Orquestador y Director Comercial cambian a `nemotron-3.5-super-vl:free` (fiable, 2+ meses en producción). Los demás se mantienen.

## 4. Verificación de conectividad

Ambos proveedores responden correctamente:

| Proveedor | Modelo probado | Resultado |
|-----------|----------------|-----------|
| OpenRouter | `nemotron-3.5-super-vl:free` | ✅ "Hola desde OpenRouter" |
| Google Gemini | `gemini-3.5-flash-lite` | ✅ "Hola desde Gemini" |

Variables verificadas en Python: `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1`, `GOOGLE_API_KEY`, `CAVA_TEST_MODE=False`.

## 5. Próximo paso (Fase EP2.2)

Activar LLM real en `src/agent/core.py`:
- Cambiar `test_mode` default a leer de `CAVA_TEST_MODE`
- Refactorizar `_crear_llm` para leer de `config/settings.py`
- Extraer tokens y latencia reales
- Manejo de errores (429, 503, reintentos)
- Fallback a `MockLLM` si no hay API key

---

**EP1 intacto:** No se modificaron buscadores, contadores, colores de chips, ni cualquier otra funcionalidad del CRM.
