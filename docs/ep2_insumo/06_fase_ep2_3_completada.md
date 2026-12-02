# FASE EP2.3 — Planner basado en reglas de negocio

**Fecha:** 01-dic-2026  
**Estado:** Completada  
**Commit:** `4c573f2` → `origin/main`

---

## 1. Qué se hizo

Se reemplazó el string matching frágil (`"investig" in msg.lower()`) por un planner basado en reglas de negocio que decide qué sub-agente activar (investigador, redactor, director_comercial, orquestador).

## 2. Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `src/agent/planner.py` | Agregar `DecisionAgente` (dataclass), `decidir_agente()` y `decidir_agente_desde_estado()` |
| `src/agent/core.py` | Usar `planner.decidir_agente_desde_estado()` en `_nodo_planificar` y `_crear_plan_desde_intencion` |
| `tests/test_planner.py` | Agregar 16 tests en `TestDecidirAgente` |

## 3. Reglas de decisión (top-down, se detienen en la primera que cumple)

| # | Agente | Palabras clave | Confianza |
|---|--------|---------------|-----------|
| 1 | Director Comercial | reactivar, frío, frio, inactivo | 0.90 |
| 2 | Investigador | investigar, buscar, analizar, empresa, mercado, competencia, lead, industria, sector | 0.85 |
| 3 | Redactor | propuesta, redactar, email, documento, escribir, plantilla | 0.85 |
| 4 | Director Comercial | pipeline, oportunidad, etapa, priorizar, gestionar, seguimiento, cerrar, negociación | 0.85 |
| 5 | Orquestador (default) | cualquier otra consulta | 0.50 |

**Nota:** La regla 1 va antes que la regla 2 para evitar que "reactivar leads fríos" matchee "lead" (investigador) en lugar de "reactivar" (director).

## 4. Contexto adicional

`decidir_agente_desde_estado()` ajusta la decisión si hay `lead_id` o `oportunidad_id` activo y el mensaje es ambiguo (orquestador por defecto):
- `oportunidad_id` → director_comercial
- `lead_id` → investigador

## 5. Verificación

| Prueba | Resultado |
|--------|-----------|
| 28 tests en `tests/test_planner.py` | ✅ 28 passed |
| AppTest con `CAVA_TEST_MODE=false` | ✅ 0 excepciones |
| Commit + push | ✅ `4c573f2` en `origin/main` |

## 6. EP1 intacto

No se modificaron buscadores, contadores, colores de chips, ni cualquier otra funcionalidad del CRM.

---

## Próximo paso (Fase EP2.4)

Tools robustas y memoria larga:
- Refactorizar 6 tools con `@tool` de LangChain y docstrings estructurados
- Agregar `historial_cliente` a `consultar_lead`
- Agregar `lru_cache` a `buscar_casos`
- Validación de entrada en tools
