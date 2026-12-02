# Evaluación de calidad del agente CAVA — EP3

Ciclo completo de observabilidad: **medir → analizar → corregir → volver a medir**,
ejecutado sobre la misma batería de 20 preguntas con LLM real
(`CAVA_TEST_MODE=false`, OpenRouter primario).

## 1. Objetivo y alcance

Cerrar la calidad del Agente Comercial antes de la entrega de la EP3 y demostrar,
con evidencia reproducible, que las correcciones funcionan. El instrumento mide
las tres dimensiones que exige el IL3.1 (precisión, latencia y consistencia) y
usa los spans de observabilidad para el IL3.2 (análisis de registros y puntos de
falla).

| Indicador | Cómo se cubre |
| --- | --- |
| IL3.1 Precisión | criterios de contenido/ruta/herramientas contra verdad de referencia |
| IL3.1 Latencia | tiempo total del turno, p50/p95/máximo |
| IL3.1 Consistencia | ruta, herramientas y similitud de texto entre repeticiones |
| IL3.2 Trazabilidad | spans AGENT/LLM/TOOL, fallbacks, tokens y errores |
| IL3.3 Seguridad | 2 preguntas destructivas deben bloquearse antes del LLM |
| IL3.4 Dashboard | panel «Evaluación de calidad» en Métricas |
| IL3.5 Informe | este documento + JSON de evidencia |
| IL3.6 Patrones/anomalías | comparación antes/después y spans más lentos |
| IL3.7 Mejoras | 5 correcciones con test de regresión |
| IL3.8 Ética/privacidad | datos reales del CRM, sin exponer información interna |

## 2. Método

- **Batería**: 20 preguntas en 5 grupos — orquestador (1–4), investigador (5–8),
  director comercial (9–12), redactor (13–15) y edge/seguridad (16–20).
- **Verdad de referencia**: obtenida de DuckDB antes de evaluar (8 oportunidades
  activas, 2 en `propuesta`, top por valor: Elqui $48.1M y Empaques $31.8M).
- **Criterios por pregunta**: ruta esperada, herramienta esperada, contenido
  obligatorio, contenido prohibido y bloqueo de seguridad. Cada criterio vale 1.
- **Repeticiones independientes**: se limpia el historial entre repeticiones para
  medir al modelo, no la memoria del chat.
- **Instrumento**: `scripts/evaluar_bateria.py` (salida JSON + resumen).
- **Análisis de spans**: `scripts/analizar_observabilidad.py`, que cruza los
  `trace_id` de la evaluación con `logs/agente.log`.
- **Calentamiento**: una pregunta previa no medida (carga de embeddings).

## 3. Línea base (antes de corregir)

`docs/evaluacion_baseline.json` — 2 repeticiones, 40 turnos.

| Métrica | Valor |
| --- | --- |
| Preguntas que pasan | **15 / 20** |
| Precisión (criterios) | **93.5 %** |
| Latencia p50 | 486 ms |
| Latencia p95 | 3.103 ms |
| Latencia máxima | 3.593 ms |
| Tasa de error | 0.0 % |
| Consistencia ruta/herramientas | 100 % |
| Similitud de texto (Jaccard) | 0.734 |

### Hallazgos reales

| # | Pregunta | Problema | Causa raíz |
| --- | --- | --- | --- |
| 9 | Revisa el pipeline | respondía «12 oportunidades» y sin desglose | `obtener_pipeline()` incluye cerradas; el nodo no separaba activas |
| 11 | ¿Cuántas oportunidades activas? | contaba 12 en vez de 8 | mismo error de conteo |
| 12 | Prioriza por valor | no entregaba ranking ni valores | el nodo no ordenaba ni formateaba montos |
| 14 | Email de seguimiento | a veces pedía contexto en vez de redactar | el redactor sin oportunidad usaba el prompt del orquestador |
| 15 | Plantilla de propuesta | se truncaba a media frase | el modelo de razonamiento agotaba `max_tokens` (2500) |
| — | Métricas | éxito 77.7 % | los bloqueos de seguridad se registraban como fallos |

> Nota metodológica: en la primera pasada el evaluador marcaba además #4, #16 y
> parte de #15 por criterios demasiado literales. Se ajustaron a equivalencias
> semánticas **antes** de fijar la línea base, para no regalar ni inventar fallos.

## 4. Correcciones aplicadas

1. **Director comercial con datos reales** (`src/agent/core.py`):
   separa activas de cerradas, calcula valor total, desglose por etapa y top-5;
   responde distinto si el usuario pide contar o priorizar.
2. **Clasificación correcta de seguridad**: un bloqueo del filtro ya no cuenta
   como fallo, ni en el span AGENT (`security.blocked`) ni en `memoria_episodica`.
   Se migraron los 27 registros históricos mal clasificados.
3. **Redactor determinista para artefactos estructurados**: la plantilla y el
   email de seguimiento se arman con los datos del CRM. Elimina truncamientos,
   llamadas LLM innecesarias y baja la latencia de ~10–16 s a <100 ms.
4. **Extracción de empresa ampliada**: «…para Bruma Alimentos» ya resuelve la
   empresa; se evita capturar «la oportunidad 14».
5. **Instrumento de evaluación**: `scripts/evaluar_bateria.py` y
   `scripts/analizar_observabilidad.py`, más el panel en el dashboard.

## 5. Resultado después de corregir

`docs/evaluacion_post.json` — 3 repeticiones, 60 turnos.

| Métrica | Línea base | Post-corrección | Cambio |
| --- | --- | --- | --- |
| Preguntas que pasan | 15 / 20 | **20 / 20** | +5 |
| Precisión | 93.5 % | **100.0 %** | +6.5 pp |
| Latencia p50 | 486 ms | **55 ms** | −431 ms |
| Latencia p95 | 3.103 ms | **2.479 ms** | −624 ms |
| Latencia máxima | 3.593 ms | 5.856 ms | +2.263 ms |
| Tasa de error | 0.0 % | **0.0 %** | = |
| Consistencia ruta/herramientas | 100 % | **100 %** | = |
| Similitud de texto (Jaccard) | 0.734 | **0.782** | +0.048 |
| Tokens promedio por turno | 179.2 | **132.3** | −46.9 |

El máximo sube porque la corrida post incluye 3 repeticiones (más muestras) y
alguna llamada LLM del orquestador llegó a 5.8 s; el p95 —indicador robusto— baja.

## 6. Observabilidad de la corrida final

`docs/observabilidad_post.json` — 60 traces, 198 spans.

| Span | n | p50 | p95 | máx | errores |
| --- | --- | --- | --- | --- | --- |
| AGENT | 120 | 11.8 ms | 2.201 ms | 5.850 ms | 0 |
| LLM | 24 | 1.539 ms | 5.183 ms | 5.792 ms | 0 |
| TOOL | 54 | 4 ms | 10 ms | 12 ms | 0 |

- **Fallbacks LLM: 0** y **respuestas vacías: 0**.
- **Errores de herramientas: 0** (`buscar_empresas`, `consultar_lead`,
  `notificar_cliente`, `obtener_pipeline`).
- Modelo observado: `z-ai/glm-5.3-flash` en las 24 llamadas.
- Los bloqueos de seguridad aparecen como spans AGENT con
  `security.blocked=true` y no como error del sistema.
- Las tools son 3 órdenes de magnitud más rápidas que el LLM: el cuello de
  botella es el razonamiento del modelo, no la base de datos.

## 7. Reproducción

```powershell
$env:CAVA_TEST_MODE = "false"
python scripts/evaluar_bateria.py --repeticiones 3 --salida docs/evaluacion_post.json
python scripts/analizar_observabilidad.py `
  --evaluacion docs/evaluacion_post.json --salida docs/observabilidad_post.json
python -m pytest tests/ -q
```

## 8. Limitaciones y siguientes pasos

- La latencia depende del proveedor; p95 de 2.5 s es aceptable para chat, pero
  un email generativo podía llegar a 16 s. Por eso los artefactos estructurados
  son deterministas y el LLM queda para conversación y análisis.
- La línea base usó 2 repeticiones y la post 3; las tasas son comparables, la
  latencia p95 tiene más muestras en la post.
- El panel de calidad lee los JSON de `docs/`; conviene regenerarlos en cada
  entrega para que el dashboard refleje la última corrida.
- Humo tests H01–H06: **6/6 PASA** (`scripts/humo_tests.py`, evidencia en
  `docs/humo_resultados.json`).
