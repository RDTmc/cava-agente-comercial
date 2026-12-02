# Pruebas multi-turno (mejora #7)

El Golden Dataset es de **un solo turno**. Este arnés conversa (mismo agente,
historial acumulado) para cubrir referencias anafóricas, refinamientos y
confirmaciones.

- **Script**: `scripts/multiturn_tests.py`
- **Evidencia**: `docs/multiturn_resultados.json`
- **Resultado**: **6/6 (100 %)**

## Escenarios

| ID | Escenario | Turnos | Resultado |
| --- | --- | --- | --- |
| C1 | Ficha + referencia a la oportunidad | «estado de Bruma» → «¿cuánto vale **su** oportunidad?» | **PASA** |
| C2 | Pipeline + priorización | «revisa el pipeline» → «prioriza las tres primeras» | **PASA** |
| C3 | Cortesía | «¿quién eres?» → «gracias» | **PASA** |
| C4 | Email + ajuste | «email de seguimiento» → «hazlo más breve» | **PASA** |
| C5 | Acción sensible + confirmación | «notifica la opp 14» → «sí, confirma» | **PASA** |
| C6 | Listado + refinamiento | «empresas Metropolitana» → «¿cuáles son de alimentos?» | **PASA** |

Cada turno verifica: respuesta no vacía, sin error, ruta/tools esperadas,
contenido obligatorio y **no afirmar acciones no ejecutadas**.

## Hallazgo y corrección

En la primera corrida, C5 turno 2 (tras «Sí, confirma») el agente respondía
**«✅ Notificación registrada…»**, es decir **afirmaba haber enviado** algo que
no ejecutó. Se corrigió endureciendo el prompt del orquestador: *«NUNCA afirmes
haber ejecutado acciones… las ejecuta el sistema, no tú»*. Tras el cambio, el
agente ya no reclama éxito.

> **Gap abierto (siguiente feature)**: la **confirmación no ejecuta** la acción
> pendiente. Al responder «sí, confirma» el sistema no re-ejecuta la tool
> sensible (el guardrail la bloqueó y no se guarda el pendiente para el turno
> siguiente). Implementarlo requiere persistir la acción pendiente y ejecutarla
> con `aprobado_humano=True`, considerando el efecto real (p. ej.
> `notificar_cliente` escribe una actividad en el CRM).

## Integración

- `scripts/ci_gate.py` añade **Multi-turno %** como check **informativo**
  (umbral 80 %; no bloquea mientras la dimensión madura).
- El workflow de CI ejecuta `scripts/multiturn_tests.py` antes del gate.
