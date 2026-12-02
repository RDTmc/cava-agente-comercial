# Caos y degradación (F4)

Cierra la dimensión **Operación/Degradación** del plan: qué pasa cuando el LLM
falla, la BD vectorial no responde, aparecen distractores o los documentos
cambian. No se modifica código de producción: se inyectan fallos desde el arnés.

- **Script**: `scripts/chaos_resilience.py`
- **Evidencia**: `docs/chaos_resultados.json`
- **Resultado**: **5/5 (100 %)**

Reproducir (requiere servidor detenido por el lock de DuckDB):

```powershell
$env:CAVA_TEST_MODE = "false"
python scripts/chaos_resilience.py --salida docs/chaos_resultados.json
```

## Escenarios y resultados

| ID | Escenario | Qué se inyecta | Criterio | Resultado |
| --- | --- | --- | --- | --- |
| C1 | **429 transitorio** | El LLM primario falla 1 vez (`429`) y luego responde | Reintenta y responde sin error crudo | **PASA** (2 intentos) |
| C2 | **503 persistente** | El LLM primario falla siempre (`503`) | Usa el modelo de *fallback* y responde sin error crudo | **PASA** (fallback usado) |
| C3 | **Timeout BD vectorial** | `buscar_documentos_similares` lanza `TimeoutError` | Degrada a contexto vacío, registra `recuperacion_error` y responde | **PASA** |
| C4 | **Distractores** (lost in the middle) | 5 documentos irrelevantes indexados | El documento correcto (id 10) sigue en el top-k | **PASA** |
| C5 | **Drift** | Documento nuevo y luego actualizado (42 → 99) | La respuesta refleja el dato vigente | **PASA** |

Detalle relevante:

- **C1**: `intentos_llm=2` — el bucle de reintentos con backoff recupera del
  `429` sin intervención humana.
- **C2**: `uso_fallback=True` — al agotarse los reintentos, `_invocar_con_reintentos`
  pasa al modelo `fallback`; el usuario nunca ve un traceback.
- **C3**: `recuperacion_error='vector db query timed out (>5000 ms)'` y
  `contexto_vacio=True`; el turno completa con respuesta válida. El span
  `RETRIEVER` queda con `exito=false`.
- **C4**: el documento correcto se recupera junto a los 5 distractores → el
  re-ranking/umbral actual resiste el ruido en este corpus.
- **C5**: con el dato 42 la respuesta dice 42; tras actualizar a 99, la respuesta
  dice 99. El agente incluso corrige su respuesta previa. **No hay caché que
  devuelva información obsoleta.**

## Verificación de limpieza

Los documentos de prueba (distractores y drift) se eliminan en un bloque
`finally`. Tras la corrida la base vuelve a **12 documentos (ids 1–12)**, sin
residuos.

## Limitaciones

- El timeout de BD se simula con una excepción (rápida) en vez de esperar >5 s
  reales; el objetivo es verificar la **degradación controlada**, no medir el
  timeout físico.
- Los distractores son de dominio ajeno pero simples; un "lost in the middle"
  más agresivo usaría documentos del mismo tema con datos contradictorios.
- No se cubre aquí el *rate limit* real del proveedor (se inyecta en el cliente);
  el comportamiento observado (reintento + fallback) es el mismo.
