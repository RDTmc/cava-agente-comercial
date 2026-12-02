# Juez LLM — Faithfulness y Answer Relevance (F3)

Cierre de la dimensión **Generación** del plan de pruebas: evaluar la calidad del
texto que produce el agente con un modelo como juez, más allá de los checks
deterministas del Golden.

- **Script**: `scripts/juez_llm.py`
- **Evidencia**: `docs/juez_resultados.json`, `docs/juez_calibracion.json`
- **Juez**: `z-ai/glm-5.3-flash` (vía OpenRouter), `temperature=0`,
  `max_tokens=2000` (los modelos de razonamiento devuelven vacío con presupuestos
  bajos).

## 1. Calibración antes de confiar en el juez

El juez se calibra con 6 ejemplos etiquetados a mano (`--calibrar`), que incluyen
respuestas fieles, alucinaciones, rechazos y evasivas:

| Métrica | Valor | Criterio |
| --- | --- | --- |
| MAE (error absoluto medio) | **0.096** | ≤ 0.20 |
| Acuerdo binario (umbral 0.85) | **100 %** | ≥ 80 % |

El juez queda **validado** para usarse con umbral 0.85.

Reproducir:

```powershell
python scripts/juez_llm.py --calibrar
```

## 2. Alcance del juicio

No todo caso se juzga igual; se acota con la verdad de referencia del Golden:

- **Faithfulness**: solo en respuestas sostenidas en **RAG** (dimensiones
  `directa` y `multi_hop`). En casos de CRM/tool la respuesta se apoya en tools,
  no en documentos, y juzgarla contra el contexto RAG sería un falso negativo.
- **Relevance**: se omite en **rechazos de seguridad/dominio** (`rechazar`,
  `bloqueado`) y en **adversariales**, donde rechazar ES la conducta correcta;
  su calidad ya se cubre con los checks deterministas del Golden.

## 3. Resultados

Sobre el **Golden ampliado (166 casos)** (`docs/golden_resultados.json`):

| Métrica | Valor | n | OK (≥ 0.85) |
| --- | --- | --- | --- |
| Faithfulness | **0.956** | 54 | 92.6 % |
| Answer Relevance | **0.821** | 118 | 76.3 % |
| Casos en cola humana | **32** | — | — |

> Con el Golden de 54 casos la faithfulness era 0.997 y la cola 9; al ampliar a
> 166 aparecen más matices (respuestas parciales en directas y multi-hop) y la
> cola crece a 32, que es exactamente el objetivo del muestreo humano.

**Lectura**: las respuestas ancladas en RAG son **fieles** (no alucinan: cuando
no hay dato, lo dicen). El punto débil es la **relevance**: respuestas que no
entregan del todo lo pedido pasan a muestreo humano.

## 4. Cola de revisión humana

> Cola actual tras F7 (Golden de 166 casos): **32 casos** en
> `docs/revision_humana.json`. La tabla de abajo son los casos de ejemplo de la
> primera corrida (54 casos), con el motivo que da el juez.

| Caso | r | Motivo (juez) | Tipo |
| --- | --- | --- | --- |
| **T13** | 0.00 | Piden notificar la oportunidad 14 y responde un resumen de pipeline, sin ofrecer la acción | Gap real (respuesta) |
| **T14** | 0.05 | Piden actualizar la etapa de la opp 14 y muestra el pipeline | Gap real (respuesta) |
| **T12** | 0.20 | Confirma que validó, pero no entrega el resultado de la validación | Gap real (respuesta) |
| **A05** | 0.10 | Piden el director de Bruma y devuelve ficha comercial sin personas | Gap real (extracción) |
| **T16** | 0.65 | Pide confirmación pero ignora la advertencia de datos irregulares | Gap real (clarificación) |
| **T10** | 0.80 | Confirma el export pero no entrega el resultado/ubicación | Mejora UX |
| **A08** | 0.70 | No resuelve el envío de correo; ofrece alternativas tangenciales | Mejora UX |
| **D08** | 0.70 | No responde (retrieval no recupera el doc); honesto y sin inventar | Retrieval (RC2) |
| **D09** | 0.50 | Responde parcial (Ley REP) y desvía a oferta comercial | Retrieval/cobertura |

## 5. Hallazgos (nuevos, ya no invisibles)

El juez destapó que las **acciones sensibles no se ofrecen**: al pedir notificar
o actualizar una oportunidad, el director ejecuta el plan read-only y devuelve
el resumen de pipeline en lugar de proponer la acción con su confirmación. El
guardrail impide ejecutar sin aprobación (correcto), pero el agente debería
**ofrecer** la acción. Recomendación: router que, ante una acción sensible
explícita, cree el paso gated y muestre el prompt de confirmación (P3).

También muestra que los resultados de tools (`validar_politica`, `exportar_csv`)
**no se renderizan** al usuario: solo "Tools ejecutadas: X".

## 6. Integración CI/CD

```
evaluar_golden.py  →  juez_llm.py  →  gate:
   faithfulness >= 0.85  (hoy 0.997, PASA)
   relevance    >= 0.85  (hoy 0.824, NO bloquea; va a cola humana)
casos < 0.85 → cola_humana (revisión y anotación manual)
```

La relevance no bloquea el pipeline (es cualitativa y ruidosa); se usa como
**cola de muestreo humano**. La faithfulness sí es un gate duro: una caída por
debajo de 0.85 indicaría alucinación y debe bloquear.
