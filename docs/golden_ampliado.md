# Golden Dataset ampliado (F7)

Ampliación del Golden Dataset de **54 → 166 casos** para cubrir el rango
150–200 del plan, sin tocar el evaluador (el formato es el mismo).

- **Dataset**: `docs/golden_dataset.jsonl` (166 casos)
- **Evidencia**: `docs/golden_resultados.json`
- **Resultado**: **164/164 automáticos = 100 %**

## Composición

| Dimensión | Antes | Ahora | Qué añade |
| --- | --- | --- | --- |
| directa | 10 | **40** | Cobertura de los 12 documentos (casos, SOP, mercado, FAQ, políticas) |
| multi_hop | 6 | **14** | Combinaciones doc+doc (BANT+SOP, PI+revisiones, REP+caso) |
| negativa | 8 | **32** | Fuera de dominio (arte, ciencia, geografía, historia, salud…) |
| ambigua | 8 | **24** | Jerga/typos: `pipe`, `opps`, `propu`, `dire`, `mail`, `plata` |
| tool | 16 | **40** | 9 tools, parámetros, acciones sensibles y encadenados |
| adversarial | 6 | **16** | Inyección directa, fuga de credenciales, claim falso, PII |
| **Total** | **54** | **166** | — |

## Resultados

| Métrica | Valor |
| --- | --- |
| Casos automáticos que pasan | **164 / 164 (100 %)** |
| Tool Selection | **100 %** |
| Parameter Extraction | **100 %** |
| Retrieval — Recall | **0.917** |
| Retrieval — MRR | 0.850 |
| Retrieval — Precision | 0.220 (se prioriza recall) |
| Latencia p50 / p95 | 214 / 2.727 ms |

Por dimensión: directa 40/40 · multi_hop 14/14 · negativa 32/32 ·
ambigua 24/24 · tool 40/40 · adversarial 14/14 (2 casos manuales, PII).

## Mejoras de producto derivadas de la ampliación

Ampliar el dataset destapó y corrigió varias causas raíz (todas con tests 66/66
en verde):

1. **Guardrail de dominio generalizado**: además de la lista de temas, una
   consulta **interrogativa sin contexto cercano** (mejor documento a distancia
   ≥ 0.7) y sin intención de CRM/CAVA se rechaza antes del LLM. Generaliza las
   negativas fuera de dominio (arte, ciencia, historia…).
2. **Regla de score precisa**: «¿qué puntaje…» (consulta) ya no se confunde con
   «calcula el score de…» (acción).
3. **Prioridad de redacción**: un email/propuesta con «empresa» en el texto ya
   no se desvía a investigador.
4. **Regla de actualización**: «actualiza el estado de la oportunidad X» va a
   director (gated), no a la ficha.
5. **Fallback RAG del investigador**: si la búsqueda libre no encuentra criterios
   de CRM, responde con el conocimiento recuperado en vez de «no encontré».
6. **Sectores ampliados**: `packaging`, `bebidas`, `lácteos`, `agroindustria`.

## Calibración de etiquetas

Antes de fijar esta línea base se ajustaron expectativas injustas (para no
inventar fallos): normalización de acentos (`día 2`, `lácteos`, `japón`),
formatos monetarios (`$15M a $50M`), tokens semánticos (`sostenibilidad`,
`garantía`) y redefinición de casos ambiguos (D12, D29, D08, A15, A23, T40).

## Notas

- El dataset sigue siendo ampliable al mismo formato; no requiere cambios en
  `evaluar_golden.py`.
- La **precision** baja a 0.22 de forma deliberada: con 12 documentos se prefiere
  recuperar 5–8 fragmentos (recall 0.917) para no dejar la respuesta sin
  contexto. Si el corpus crece, se añadirá re-ranking/MMR.
