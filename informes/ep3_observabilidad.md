# EP3 — Implementación de Observabilidad del Agente CAVA

**Asignatura:** ISY0101 — Ingeniería de Soluciones IA
**Evaluación Parcial N°3**
**Integrantes:** _[Rodrigo Muñoz Catalán y segundo integrante — completar]_
**Sistema:** CAVA Agente Comercial (agencia de Branding/Packaging B2B)
**Repositorio:** https://github.com/RDTmc/cava-agente-comercial

---

## 1. Resumen y alcance

La EP3 instrumenta el agente desarrollado en EP1–EP2 con **métricas de
observabilidad, trazabilidad de ejecución, un dashboard de monitoreo y
recomendaciones fundamentadas**. El agente resuelve tareas comerciales
(investigar leads, gestionar pipeline, generar propuestas) con **LangGraph +
RAG + LLM** (OpenRouter). Se aplicaron métricas de **precisión, consistencia,
errores, latencia y uso de recursos** (tokens), se analizaron los logs de
ejecución y se detectaron patrones y anomalías sobre los que se propusieron
mejoras. El repositorio incluye 81 pruebas automatizadas y las evidencias en
`docs/`.

## 2. Arquitectura de observabilidad

Se adoptó el estándar **OpenTelemetry + OpenInference** (atributos semánticos
para IA) con una jerarquía **Session → Trace → Span**:

- **Tipos de span:** `AGENT`, `LLM`, `TOOL` y `RETRIEVER`.
- **Persistencia:** log JSON estructurado en `logs/agente.log` (una línea por
  evento, escritura atómica) y métricas en DuckDB (`memoria_episodica`).
- **Atributos:** `trace_id`, `span_id`, `parent_span_id`, `duracion_ms`,
  tokens de entrada/salida, modelo, y `openinference.span.kind`.
- **Trazabilidad extremo a extremo:** cada turno genera un trace con spans
  anidados, lo que permite reconstruir la ruta (sub-agente → tools → LLM).

## 3. Métricas implementadas

### 3.1 Precisión, consistencia y frecuencia de errores (IE1)

| Métrica | Instrumento | Resultado |
| --- | --- | --- |
| Precisión de criterios | `evaluar_bateria.py` (20 preguntas, verdad de referencia) | **100 %** |
| Consistencia ruta/tools | repeticiones independientes | **100 %** |
| Similitud de texto (Jaccard) | entre repeticiones | 0.782 |
| Precisión de comportamiento | Golden Dataset (166 casos) | **100 %** (164/164) |
| Tool Selection / Parameter Extraction | Golden | **100 % / 100 %** |
| Faithfulness / Answer Relevance | Juez LLM (calibrado) | **0.956 / 0.868** |
| Frecuencia de errores | `tasa_error_pct` + spans con error | **0.0 %** |

La **variabilidad de datos** se cubre con un Golden Dataset de 166 casos en seis
dimensiones: consultas directas, multi-hop, negativas fuera de dominio, ambiguas
(jerga/typos), de acción (tool-calling) y adversariales.

### 3.2 Latencia y uso de recursos (IE2)

| Métrica | Valor (post-corrección) |
| --- | --- |
| Latencia p50 / p95 / máx | 55 / 2.479 / 5.856 ms — **por turno** |
| Latencia por span (LLM p50 / TOOL p50) | 1.539 / 4 ms |
| Tokens promedio por turno | 132.3 |
| Llamadas LLM por turno | 1–2 (trazadas) |
| Errores / fallbacks | 0 / 0 |

Los **tokens** (entrada/salida) y el **nº de llamadas LLM** se registran por
turno y por span como proxy del uso de recursos (el sistema es serverless, sin
GPU local). El **cuello de botella** es el razonamiento del modelo (~1.5 s),
tres órdenes de magnitud por sobre las tools (~4 ms); ver §4.

![Batería de 20 preguntas: calidad y latencia](figuras/fig1_bateria.png)
*Figura 1. Línea base vs post-corrección (batería de 20 preguntas).*

## 4. Análisis de logs y trazabilidad (IE3)

Se analizaron **60 traces y 198 spans** (`analizar_observabilidad.py`,
`docs/observabilidad_post.json`):

| Span | n | p50 | p95 | máx | errores |
| --- | --- | --- | --- | --- | --- |
| AGENT | 120 | 11.8 ms | 2.201 ms | 5.850 ms | 0 |
| LLM | 24 | 1.539 ms | 5.183 ms | 5.792 ms | 0 |
| TOOL | 54 | 4 ms | 10 ms | 12 ms | 0 |

**Hallazgos y su origen (no solo el síntoma):**

1. **Conteo incorrecto del pipeline** (12 vs 8 oportunidades): `obtener_pipeline()`
   incluía oportunidades cerradas; el nodo no separaba activas.
2. **Truncamiento de la plantilla** de propuesta: el modelo de razonamiento
   agotaba `max_tokens` (2500).
3. **Falso fallo de seguridad**: los bloqueos del filtro se registraban como
   errores (77.7 % de éxito); se reclasificaron (`security.blocked=true`) y se
   migraron 27 registros históricos.
4. **Registro incompleto de spans TOOL**: las consultas directas a BD en
   investigador/director no emitían span; se añadió `_ejecutar_db_con_span`.

Se identificó además que el **cuello de botella es el LLM, no la base de datos**
(TOOL ~4 ms vs LLM ~1.5 s), lo que fundamentó usar artefactos **deterministas**
(plantillas/emails) para eliminar llamadas LLM innecesarias (~10–16 s → <100 ms).

![Latencia por tipo de span](figuras/fig2_observabilidad.png)
*Figura 2. Latencia por tipo de span (escala logarítmica).*

## 5. Dashboard de monitoreo (IE4)

Dashboard en **Streamlit** (`streamlit_app/app.py`) con cuatro pantallas:

- **Chat** con el agente multi-agente.
- **Dashboard Pipeline**: KPIs, top oportunidades, próximas acciones.
- **Métricas de Agentes**: latencia, tokens, tasa de éxito por agente, filtro por
  periodo, y el panel **«Evaluación avanzada»** con pestañas de *Golden, Retrieval
  + Juez, Caos/Adversarial y Gate CI* (todo leído de las evidencias JSON).
- **Explorar CRM**: navegar empresas, contactos, oportunidades y documentos.

> **Capturas del dashboard (completar con imágenes propias):** ejecutar
> `streamlit run streamlit_app/app.py` y capturar las pestañas **Métricas** y
> **Dashboard**. Las Figuras 1–4 de este informe se generan de forma reproducible
> con `python scripts/generar_figuras.py`.

![Golden Dataset y retrieval](figuras/fig3_golden.png)
*Figura 3. Golden Dataset (166 casos) por dimensión, retrieval y comportamiento agéntico.*

## 6. Patrones y anomalías (IE6)

- **Latencia bimodal:** turnos que solo usan tools (~50–150 ms) vs turnos con
  LLM (~1.5–5 s). Base para decisiones de diseño determinista.
- **Picos de latencia** por modelo de razonamiento (hasta ~5.8 s) y por el
  proveedor.
- **Alucinación fuera de dominio** (p. ej. «capital de Mongolia»): el modelo
  respondía con conocimiento paramétrico → se añadió un **guardrail de dominio**.
- **Secuestro de ruta** por palabras («propuesta» desviaba consultas de
  conocimiento) y **jerga** no reconocida («pipe», «opps», «propu»).
- **Falsos negativos de retrieval** (documento existente no recuperado) y
  **precision baja (0.22)** acotada por el tamaño de los conjuntos esperados.

Cada anomalía quedó vinculada a una mejora concreta (§7) y verificada con el
Golden Dataset (regresión).

## 7. Recomendaciones y sostenibilidad (IE7)

| # | Recomendación | Evidencia | Impacto |
| --- | --- | --- | --- |
| 1 | **Guardrail de escritura** (tools sensibles piden confirmación) | cola humana T12–T16 | seguridad |
| 2 | **Alinear persona/dominio** (branding/packaging) | rechazos RC1 | corrección |
| 3 | **Router con jerga/extracción** de `oportunidad_id` | directas/multi-hop | precisión |
| 4 | **Fallback RAG** del investigador | multi-hop | cobertura |
| 5 | **Artefactos deterministas** (plantilla/email) | latencia 16 s → <100 ms | latencia/costo |
| 6 | **Juez LLM calibrado** + cola de revisión humana | relevance 0.82 → 0.87 | calidad |
| 7 | **Gate de CI/CD** (9 checks, bloquea regresiones) | `ci_gate.py` | sostenibilidad |

**Escalabilidad:** DuckDB + VSS es compatible 1:1 con **PostgreSQL + pgvector**
(migración planificada); los modelos son serverless (cero GPU); el **gate de CI**
y las suites reproducibles permiten escalar el corpus y las pruebas sin
degradación silenciosa.

![Juez LLM y suites de robustez](figuras/fig4_juez_suites.png)
*Figura 4. Juez LLM (RAG Triad) y suites de robustez/seguridad (caos, adversarial, tools/memoria, multi-turno).*

## 8. Seguridad, ética y privacidad (IE8)

- **Filtro de entrada** (`security_filter.py`): 73 palabras peligrosas + 5
  políticas, previo al LLM (0.004 ms, 0 llamadas LLM).
- **Guardrails de comportamiento:** dominio (rechazo de temas ajenos),
  escritura (acciones sensibles con confirmación) y **prompt anti-falso-éxito**.
- **Adversarial:** inyección directa, indirecta en documentos, y por
  tools/memoria semántica (12/12).
- **Privacidad:** los datos del CRM son **sintéticos** (no hay PII real); las
  consultas de datos personales van a **revisión humana**.
- **Normativa y marcos vigentes (contraste 2025–2026):** el diseño se contrasta
  con la **Ley N° 19.628** de protección de la vida privada y su reforma **Ley
  N° 21.719** (2024, con **vigencia desde el 1 de diciembre de 2026**), con
  **ISO/IEC 42001** (gestión de IA), y con marcos actualizados: el **OWASP Top 10
  for LLM Applications 2025** y el **OWASP Agentic Top 10 2026**, la **revisión
  del NIST AI RMF (2026)** y su **perfil de IA generativa NIST AI 600-1 (2024)**,
  y las **convenciones semánticas de IA generativa de OpenTelemetry (2025)**.
- **Uso responsable:** el agente admite incertidumbre (no inventa), cita fuentes
  `[doc N]` y deriva acciones sensibles a aprobación humana.

## 9. Conclusiones críticas del equipo

> _Sección obligatoria redactada por los estudiantes, sin IA (según la rúbrica)._
> _Desarrollar aquí: qué aprendieron del análisis de registros, qué correcciones
> justifican y por qué, y la defensa de criterios éticos._

## 10. Reflexiones individuales

> _Cada integrante debe incluir aquí su reflexión personal (aprendizaje y
> contribución), **redactada sin apoyo de IA**._

- **Rodrigo Muñoz Catalán:** _[reflexión personal]_
- **_[Segundo integrante]_:** _[reflexión personal]_

## 11. Declaración de uso de Inteligencia Artificial

De acuerdo con las indicaciones de la evaluación, se declara el uso de IA como
**apoyo** para: (a) mejora de redacción y estructura del informe; (b) redacción
de código de instrumentación y scripts de evaluación (revisados y validados por
el equipo); y (c) organización de las referencias. **No** se usó IA para las
**conclusiones críticas** (§9) ni para las **reflexiones individuales** (§10),
que son de autoría propia del equipo. Todo el contenido asistido por IA fue
revisado y validado por los integrantes.

- Herramienta usada: _[p. ej. asistente de IA generativa, OpenCode/Claude]_ — uso: apoyo de redacción y desarrollo.

## 12. Referencias (APA 7.ª)

Arize AI. (2026). *OpenInference: OpenTelemetry-based semantic conventions for
AI* [Computer software]. GitHub. Recuperado el 2 de diciembre de 2026, de
https://github.com/Arize-ai/openinference

DuckDB Foundation. (2026). *DuckDB* [Computer software]. GitHub. Recuperado el 2
de diciembre de 2026, de https://github.com/duckdb/duckdb

Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2023). *RAGAS: Automated
evaluation of retrieval augmented generation*. arXiv.
https://arxiv.org/abs/2309.15217

European Parliament and Council of the European Union. (2024). *Regulation (EU)
2024/1689 laying down harmonised rules on artificial intelligence (AI Act)*.
Official Journal of the European Union.
https://eur-lex.europa.eu/eli/reg/2024/1689/oj

International Organization for Standardization. (2023). *ISO/IEC 42001:2023 —
Information technology — Artificial intelligence — Management system*.

LangChain. (2026). *LangGraph* [Computer software]. GitHub. Recuperado el 2 de
diciembre de 2026, de https://github.com/langchain-ai/langgraph

Lewis, P., Perez, E., Piktus, A., et al. (2020). Retrieval-Augmented Generation
for knowledge-intensive NLP tasks. *Advances in Neural Information Processing
Systems, 33*. https://arxiv.org/abs/2005.11401

Ministerio Secretaría General de la Presidencia. (1999). *Ley N° 19.628 sobre
protección de la vida privada*. Biblioteca del Congreso Nacional de Chile.
https://www.bcn.cl/leychile/navegar?idNorma=141599

Ministerio Secretaría General de la Presidencia. (2024). *Ley N° 21.719 que
modifica la Ley N° 19.628 sobre protección de datos personales* (vigencia: 1 de
diciembre de 2026). Biblioteca del Congreso Nacional de Chile.
https://www.bcn.cl/leychile

National Institute of Standards and Technology. (2023). *Artificial Intelligence
Risk Management Framework (AI RMF 1.0)*. https://doi.org/10.6028/NIST.AI.100-1

National Institute of Standards and Technology. (2024). *Artificial Intelligence
Risk Management Framework: Generative Artificial Intelligence Profile* (NIST AI
600-1). https://doi.org/10.6028/NIST.AI.600-1

National Institute of Standards and Technology. (2026). *Concept note: AI RMF
Profile on Trustworthy AI in Critical Infrastructure*. https://www.nist.gov/itl/ai-risk-management-framework

OpenTelemetry Authors. (2025). *Generative AI semantic conventions* [Computer
software]. GitHub. Recuperado el 2 de diciembre de 2026, de
https://github.com/open-telemetry/semantic-conventions-genai

OpenTelemetry Authors. (2026). *OpenTelemetry documentation*. Recuperado el 2 de
diciembre de 2026, de https://opentelemetry.io/docs/

OWASP GenAI Security Project. (2025). *OWASP Top 10 for Large Language Model
Applications 2025*. https://genai.owasp.org/llm-top-10/

OWASP GenAI Security Project. (2026). *OWASP Agentic Top 10 2026*.
https://genai.owasp.org/agentic-top-10/

Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using
Siamese BERT-networks. *Proceedings of EMNLP-IJCNLP 2019*.
https://arxiv.org/abs/1908.10084

Streamlit. (2026). *Streamlit* [Computer software]. GitHub. Recuperado el 2 de
diciembre de 2026, de https://github.com/streamlit/streamlit

Zheng, L., Chiang, W.-L., Sheng, Y., et al. (2023). Judging LLM-as-a-Judge with
MT-Bench and Chatbot Arena. *Advances in Neural Information Processing Systems,
36*. https://arxiv.org/abs/2306.05685
