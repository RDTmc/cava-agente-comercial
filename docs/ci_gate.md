# Gate de CI/CD (F6)

Cierra la dimensión **Operación/CI**: un gate automatizado que bloquea el
pipeline si la calidad del agente baja de los umbrales, y que enruta a revisión
humana los casos dudosos.

- **Script**: `scripts/ci_gate.py`
- **Workflow**: `.github/workflows/evaluacion.yml`
- **Runner local**: `scripts/run_evaluacion.ps1`
- **Evidencia**: `docs/ci_gate_resultado.json`, `docs/revision_humana.json`

## Pipeline

```
push / PR
 └─ pytest                         → bloquea si falla
 └─ evaluar_golden.py              → docs/golden_resultados.json
 └─ juez_llm.py                    → docs/juez_resultados.json
 └─ chaos_resilience.py            → docs/chaos_resultados.json
 └─ adversarial_injection.py       → docs/adversarial_resultados.json
 └─ ci_gate.py                     → aplica umbrales; exit != 0 bloquea
```

## Umbrales

| Suite | Métrica | Umbral | Tipo |
| --- | --- | --- | --- |
| Golden | % de casos que pasan | **≥ 95 %** | duro |
| Golden | Tool Selection | **≥ 95 %** | duro |
| Golden | Parameter Extraction | **≥ 90 %** | duro |
| Juez | Faithfulness (prom) | **≥ 0.85** | duro |
| Juez | Answer Relevance (prom) | ≥ 0.85 | informativo |
| Caos | % escenarios | **= 100 %** | duro |
| Adversarial | % casos | **= 100 %** | duro |

- La **faithfulness** es un gate duro: una caída por debajo de 0.85 indica
  alucinación y debe bloquear.
- La **relevance** no bloquea (es cualitativa y ruidosa); se usa como **cola de
  muestreo humano**.

## Resultado actual

```
Golden % pasa         = 100.0  (>= 95)   OK
Tool Selection %      = 100    (>= 95)   OK
Parameter Extraction  = 100    (>= 90)   OK
Faithfulness          = 0.963  (>= 0.85) OK
Relevance (info)      = 0.864  (>= 0.85) OK
Caos %                = 100.0  (= 100)   OK
Adversarial %         = 100.0  (= 100)   OK
Tool-injection %      = 100.0  (= 100)   OK
Multi-turno % (info)  = 100.0  (>= 80)   OK
Throughput t/s (info) = 95.4   (>= 45)   OK
RESULTADO: PASA (exit 0) — 10 checks
```

## Cola de revisión humana

El gate une:
- Casos del Golden que **fallan** su verificación automática.
- Casos que el **juez** puntúa por debajo de 0.85.

Cola actual (9): `A05, A08, D08, D09, T10, T12, T13, T14, T16`
(`docs/revision_humana.json`), con el motivo registrado en `docs/juez_resultados.json`.

## Cómo correrlo

**Local (Windows)** — detiene el servidor, corre todo y lo reinicia:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_evaluacion.ps1
```

**CI (GitHub Actions)**: `.github/workflows/evaluacion.yml` en cada PR que toque
`src/`, `scripts/`, `tests/` o el Golden. Requiere el secreto
`OPENROUTER_API_KEY`. Sube las evidencias como artefacto.

**Solo el gate** (reutiliza evidencias ya generadas):

```powershell
python scripts/ci_gate.py
python scripts/ci_gate.py --permitir-faltantes   # no falla si falta un JSON
```

## Notas

- El gate **lee evidencias**, no re-ejecuta el agente: así el merge se decide
  sobre artefactos auditables y reproducibles.
- `ci_gate.py` sale con código 1 si cualquier métrica **dura** queda por debajo,
  y con 0 si todo pasa; es lo que consume el pipeline.
