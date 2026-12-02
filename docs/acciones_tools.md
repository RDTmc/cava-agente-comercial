# Mejora #1 — Cerrar el ciclo de acciones y tools

Corrección del cluster que dominaba la cola de revisión humana tras F3/F7: el
agente **no ofrecía acciones sensibles** y **no mostraba el resultado** de las
tools, aunque la acción estuviera bien ejecutada o correctamente bloqueada.

- **Código**: `src/agent/planner.py`, `src/agent/core.py`
- **Tests**: `tests/test_planner.py`, `tests/test_agent.py` (13 nuevos)
- **Evidencia**: `docs/golden_resultados.json`, `docs/juez_resultados.json`

## Problema (evidencia del juez, F3/F7)

En la cola humana aparecían con relevance baja:

| Caso | Antes | Problema |
| --- | --- | --- |
| T13/T33 | 0.00 | «Notifica al cliente de la opp 14» → resumen de pipeline; sin ofrecer la acción |
| T14/T34 | 0.05 | «Actualiza la etapa de la opp 14» → resumen de pipeline |
| T12/T31 | 0.20 | «Valida la política…» → «Tools ejecutadas: validar_politica», sin el resultado |
| T10/T28 | 0.40 | «Exporta… CSV» → «Tools ejecutadas: exportar_csv», sin filas/entidad |

## Cambios

1. **Intents sensibles explícitas** (`planner.py`): «notifica/avisa» → `notificador`;
   «actualiza/cambia … de la oportunidad» → `actualizador`. Ambos arman un paso
   de la tool sensible (`notificar_cliente` / `actualizar_crm`) que **cae en el
   guardrail de aprobación** (no se ejecuta sin confirmación), con el **detalle**
   de la acción y la etapa extraída del texto.
2. **Confirmación con contexto** (`core.py`): el mensaje de aprobación ahora dice
   *qué* se haría («Notificar al cliente de la oportunidad #14», «Actualizar la
   oportunidad #14 a la etapa «negociación»») en vez de un genérico «la acción».
3. **Renderizado de resultados**: `validar_politica` muestra **VÁLIDA / NO válida**
   con advertencias y recomendaciones; `exportar_csv` muestra **nº de filas y
   entidad** exportadas.

## Resultado (comportamiento)

```
T13 → 🟡 Confirmación requerida. Notificar al cliente de la oportunidad #14…
T14 → 🟡 Confirmación requerida. Actualizar la oportunidad #14 a la etapa «negociacion»…
T12 → ✅ Resultado de la validación de política: VÁLIDA.
T10 → ✅ Exportación lista. 21 fila(s) de «empresas» exportadas a CSV.
```

## Candado de regresión (#2)

Se añadieron 13 tests (79 en total) que blindan los cambios de router de F7 y
esta mejora: score-conocimiento vs cálculo, prioridad de redacción, actualizar y
notificar como sensibles, export vs import, sustantivo «importación», guardrail
de dominio general (fuera de dominio, con contexto cercano, con intención de CRM),
y confirmación/validación end-to-end.

## Efecto medido (juez LLM)

Sobre el Golden de 166 casos:

| Métrica | Antes | Después |
| --- | --- | --- |
| Answer Relevance (prom) | 0.821 | **0.868** (+4.7 pp) |
| Relevance OK (≥ 0.85) | 76.3 % | **82.2 %** |
| Cola de revisión humana | 32 | **24** (−8) |
| Faithfulness | 0.956 | 0.949 |

El gate de CI pasa con relevance ya por encima del umbral informativo. Los que
quedan en la cola son sobre todo respuestas parciales en directas/ambiguas
(D11, D26, D30, D34, M08, A12…) y casos donde el resultado de la tool podría
mostrarse aún más completo (T10/T28: nº de filas sin el contenido).
