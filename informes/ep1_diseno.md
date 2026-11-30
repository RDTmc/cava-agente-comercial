# Informe Técnico EP1: Diseño de Solución con LLM y RAG para CAVA Estudio

**Fecha:** Noviembre 2026  
**Autor:** Rodrigo Muñoz Catalán  
**Repositorio:** https://github.com/RDTmc/cava-agente-comercial

---

## 1. Análisis del Caso Organizacional

### 1.1 Perfil de la Organización

| Atributo | Detalle |
|----------|---------|
| **Nombre** | CAVA Estudio |
| **Ubicación** | Chile |
| **Años de trayectoria** | +15 años |
| **Especialidad** | Branding, Packaging, Comunicación de Marca |
| **Equipo** | 1 persona principal (Patricio, Director) + freelancers |
| **Tipo** | Agencia de diseño (PYME) |

### 1.2 Problema Organizacional

CAVA Estudio opera con **12+ herramientas desconectadas** (Zoho Mail, Supabase, Google Drive, Notion, LinkedIn, Semrush, Figma, ChatGPT Plus, etc.), generando:

- **Información dispersa** en múltiples plataformas sin integración
- **~10+ horas/semana** en tareas manuales de copiado entre apps
- **60-80% de leads sin procesar** por falta de seguimiento sistemático
- **Falsa ilusión de "usar IA"** (solo ChatGPT manual, sin agentes autónomos)
- **Costo real estimado:** $800,000-1,200,000/mes en tiempo perdido y oportunidades no capturadas

### 1.3 Objetivos de la Intervención

| Objetivo | Métrica de Éxito |
|----------|------------------|
| Automatizar investigación de leads | 50+ leads procesados/mes |
| Orquestar pipeline comercial | 30%+ tasa conversión, <30 días cierre |
| Generar propuestas automáticas | 10+ propuestas/mes |
| Reducir tiempo manual | 2+ horas/día ahorradas |
| Centralizar conocimiento | Base de conocimiento consultable (RAG) |

### 1.4 Datos Disponibles (Simulados para Desarrollo)

| Fuente | Tipo | Estado | Uso en Solución |
|--------|------|--------|-----------------|
| **CRM (PostgreSQL/DuckDB)** | Estructurado | Simulado | Empresas, contactos, oportunidades, actividades |
| **Base de Conocimiento** | Semi-estructurado | Simulado | Casos de estudio, SOPs, investigaciones, plantillas |
| **Email (Zoho/Gmail)** | No estructurado | Simulado | Ingesta de leads, seguimientos |
| **LinkedIn / Semrush** | Externo API | Simulado | Enriquecimiento de leads, investigación mercado |

### 1.5 Restricciones y Requerimientos

- **Presupuesto:** Modelo freemium/low-cost (OpenRouter modelos gratuitos)
- **Infraestructura:** Local (DuckDB + VSS), sin Docker pesado (RAM limitada: 12 GB)
- **Privacidad:** Datos sintéticos en desarrollo, sin PII real
- **Escalabilidad:** Arquitectura compatible con migración futura a PostgreSQL + pgvector
- **Observabilidad:** Métricas integradas (latencia, tokens, éxito, costos)

### 1.6 Justificación de Agentes IA + RAG

La complejidad del flujo comercial (investigación → calificación → propuesta → cierre) requiere:
- **Razonamiento multi-paso** (no solo Q&A simple)
- **Memoria persistente** entre interacciones (contexto cliente, histórico)
- **Autonomía graduada** (Green/Yellow/Red) para decisiones comerciales sensibles
- **Recuperación semántica** de casos/SOPs para fundamentar propuestas

---

## 2. Formulación de Prompts Optimizados

### 2.1 Orquestador Principal (Nemotron 3 Ultra)

```python
system_prompt = """Eres el Orquestador Principal de CAVA Estudio.
Coordinas: Investigador, Director Comercial, Redactor.
TU ROL: 1) Entender solicitud usuario, 2) Recuperar contexto (RAG+memoria),
3) Decidir sub-agente/herramienta, 4) Mantener coherencia conversacional.
REGLAS: Responde en español. Sé conciso y orientado a acción.
Si no hay info suficiente → activa Investigador.
Si es decisión pipeline → activa Director Comercial.
Si es redacción → activa Redactor."""
```

**Justificación:** Modelo más capaz (550B params) para razonamiento complejo y routing. Ventana 1M tokens permite contexto completo.

### 2.2 Agente Investigador (GLM 5.3 Flash)

```python
system_prompt = """Eres el Agente Investigador de CAVA Estudio.
Función: Investigar empresas, mercados, competencia antes de contactos.
HERRAMIENTAS: consultar_lead, buscar_casos, validar_politica.
PROCEDIMIENTO: 1) Identificar necesidad, 2) Usar tools, 3) Sintetizar hallazgos,
4) Guardar en memoria semántica. OUTPUT: JSON estructurado con empresa,
industria, productos, competidores, problemas, oportunidades, fuentes."""
```

**Justificación:** GLM 5.3 Flash integra tools nativas, esquemas JSON y razonamiento a bajo costo ($0.0356/1M in). Ideal para tareas agénticas con function calling.

### 2.3 Director Comercial (Nemotron 3 Ultra)

```python
system_prompt = """Eres el Director Comercial de CAVA Estudio.
Gestionas pipeline, priorizas oportunidades, decides próximos pasos.
AUTONOMÍA GRADUADA:
🟢 VERDE (Autónomo): Clasificar lead, enviar seguimiento, actualizar CRM.
🟡 AMARILLO (Propone+Aprueba): Cambiar etapa, enviar propuesta, escalar.
🔴 ROJO (Humano autoriza): Descuento >10%, cliente premium, cancelar proyecto.
HERRAMIENTAS: actualizar_crm, notificar_cliente, generar_propuesta."""
```

**Justificación:** Decisiones comerciales de alto impacto requieren máximo razonamiento (Nemotron 3 Ultra). Autonomía graduada alinea con riesgo negocio.

### 2.4 Redactor Comercial (Qwen 3.7 Flash)

```python
system_prompt = """Eres el Redactor Comercial de CAVA Estudio.
Generas propuestas, emails, documentos desde plantillas con variables {{}}.
REGLAS: Tono profesional/experto en branding/packaging. Incluye valor, próximos pasos, CTA.
Propuestas 2-4 págs, emails 150-300 palabras. Usa plantillas BD (id=1 branding)."""
```

**Justificación:** Qwen 3.7 Flash optimizado para procesar grandes volúmenes de texto recuperado (RAG) a costo mínimo ($0.03/1M in). Ideal para generación de documentos largos.

---

## 3. Diseño e Implementación de Pipeline RAG

### 3.1 Arquitectura del Pipeline RAG

```
┌─────────────────────────────────────────────────────────────┐
│                    PIPELINE RAG CAVA                         │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  CONSULTA USUARIO                                            │
│       │                                                      │
│       ▼                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐     │
│  │  EMBEDDING  │───▶│  VECTOR DB  │───▶│  RERANKING  │     │
│  │ (Local SBERT)│    │  (DuckDB    │    │  (Coseno    │     │
│  │  384 dims)  │    │  + VSS)     │    │  >= 0.7)    │     │
│  └─────────────┘    └─────────────┘    └─────────────┘     │
│       │                                        │             │
│       ▼                                        ▼             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │           CONTEXTO RECUPERADO (Top-K)                │    │
│  │  • Documentos conocimiento (casos, SOPs, FAQs)       │    │
│  │  • Hechos semánticos (entidades, relaciones)         │    │
│  │  • Memoria episódica (ejecuciones previas)           │    │
│  └─────────────────────────────────────────────────────┘    │
│       │                                                      │
│       ▼                                                      │
│  INYECCIÓN EN PROMPT DEL AGENTE CORRESPONDIENTE             │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 Fuentes de Datos Integradas

| Fuente | Tipo | Embedding | Índice | Actualización |
|--------|------|-----------|--------|---------------|
| **Casos de estudio** | Markdown + JSON | SBERT 384d | HNSW coseno | Manual/Seed |
| **SOPs Comerciales** | Markdown | SBERT 384d | HNSW coseno | Manual |
| **Investigaciones Mercado** | Texto | SBERT 384d | HNSW coseno | Periódica |
| **Plantillas** | Markdown + variables | SBERT 384d | HNSW coseno | Manual |
| **FAQs / Políticas** | Texto | SBERT 384d | HNSW coseno | Manual |
| **Memoria Semántica** | Hechos estructurados | SBERT 384d | HNSW coseno | Automática (consolidación) |
| **Memoria Episódica** | Logs ejecuciones | - | B-tree (fecha/agente) | Automática |

### 3.3 Flujo de Información Detallado

1. **Ingesta:** Scripts de seed (`scripts/seed_data.py`) poblan DuckDB con datos sintéticos realistas (20 empresas chilenas, 12 casos/SOPs, 7 hechos semánticos)
2. **Embedding:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dims, multilingüe, local, gratuito)
3. **Indexación:** HNSW en DuckDB VSS (`metric=cosine, m=16, ef_construction=64`)
4. **Recuperación:** Operador `<=>` (distancia coseno) nativo en DuckDB → compatible 1:1 con pgvector
5. **Inyección:** Top-K documentos + hechos semánticos relevantes → System Message del agente
6. **Consolidación:** Memoria episódica → hechos semánticos (batch semanal)

### 3.4 Decisiones Técnicas Clave

| Decisión | Justificación |
|----------|---------------|
| **DuckDB + VSS vs PostgreSQL + pgvector** | Cero Docker, RAM mínima (~50 MB), SQL compatible 1:1 con pgvector (operador `<=>`, tipo `FLOAT[n]`, HNSW). Migración futura trivial. |
| **SBERT Local vs OpenAI Embeddings** | Costo cero, privacidad total, latencia <50ms local. 384 dims suficiente para dominio específico. |
| **HNSW vs IVF/Flat** | HNSW mejor recall/latencia para datasets <100K vectores. Parámetros `m=16, ef=64` balanceados. |
| **Chunking** | Documentos completos (casos/SOPs <2K tokens). No chunking necesario en MVP. |

---

## 4. Arquitectura de la Solución

### 4.1 Diagrama de Arquitectura (Capas)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    SISTEMA CAVA AGENTE COMERCIAL                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    CAPA DE PRESENTACIÓN (Streamlit)                │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐               │  │
│  │  │   Chat UI   │  │  Pipeline   │  │  Métricas   │               │  │
│  │  │  (Multi-    │  │  Kanban     │  │  Agentes    │               │  │
│  │  │   agente)   │  │  Dashboard  │  │  (Latencia, │               │  │
│  │  └─────────────┘  └─────────────┘  │   Tokens,   │               │  │
│  │                                     │   Éxito)    │               │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    CAPA DE ORQUESTACIÓN (LangGraph)                │  │
│  │  ┌─────────────────────────────────────────────────────────────┐  │  │
│  │  │              GRAFO DE ESTADOS (StateGraph)                   │  │  │
│  │  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐      │  │  │
│  │  │  │Orquest.  │ │Investig. │ │Director  │ │Redactor  │      │  │  │
│  │  │  │ador      │ │ador      │ │Comercial │ │          │      │  │  │
│  │  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘      │  │  │
│  │  │  ┌──────────┐ ┌──────────┐                                 │  │  │
│  │  │  │Ejecutar  │ │Recuperar │                                 │  │  │
│  │  │  │Herram.   │ │Contexto  │                                 │  │  │
│  │  │  └──────────┘ └──────────┘                                 │  │  │
│  │  └─────────────────────────────────────────────────────────────┘  │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    CAPA DE MEMORIA                                 │  │
│  │                                                                     │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │  │
│  │  │  CORTO PLAZO │  │  LARGO PLAZO │  │  EPISÓDICA   │           │  │
│  │  │  (Sesión     │  │  (DuckDB     │  │  (DuckDB     │           │  │
│  │  │   Buffer)    │  │   + VSS)     │  │   Logs)      │           │  │
│  │  │  ┌────────┐  │  │  ┌────────┐  │  │  ┌────────┐  │           │  │
│  │  │  │Historial│  │  │  │Semánt. │  │  │  │Ejecuc. │  │           │  │
│  │  │  │Conv.    │  │  │  │Hechos  │  │  │  │Tokens, │  │           │  │
│  │  │  │(20 turns)│  │  │  │HNSW   │  │  │  │Latencia│  │           │  │
│  │  │  └────────┘  │  │  └────────┘  │  │  └────────┘  │           │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘           │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    CAPA DE DATOS (DuckDB + VSS)                    │  │
│  │                                                                     │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐    │  │
│  │  │ CRM Tables │ │ Vector     │ │ Memoria    │ │ Plantillas │    │  │
│  │  │ (empresas, │ │ Tables     │ │ Semántica  │ │ / SOPs     │    │  │
│  │  │ contactos, │ │ (docs,     │ │ (hechos,   │ │ (propuestas│    │  │
│  │  │ opps, acts)│ │  hechos)   │ │  HNSW)     │ │  emails)   │    │  │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘    │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                    CAPA DE OBSERVABILIDAD                          │  │
│  │                                                                     │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐    │  │
│  │  │ Métricas   │ │ Logs       │ │ Trazas     │ │ Alertas    │    │  │
│  │  │ (Latencia, │ │ Estructur. │ │ (LangGraph │ │ (Umbrales │    │  │
│  │  │ Tokens,    │ │ (JSON)     │ │  events)   │ │  tokens,   │    │  │
│  │  │ Éxito, $)  │ │            │ │            │ │  latencia) │    │  │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘    │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Componentes Clave y Tecnologías

| Capa | Componente | Tecnología | Justificación |
|------|------------|------------|---------------|
| **Presentación** | Chat + Dashboard | Streamlit | Python nativo, prototipado rápido, componentes interactivos |
| **Orquestación** | Grafo de estados | LangGraph | Control de flujo explícito, ciclos, branching, human-in-the-loop |
| **LLM Provider** | OpenRouter | OpenAI-compatible API | Acceso a modelos gratuitos (Nemotron, GLM, Qwen) + pago barato |
| **Modelos** | Ver §2 | Nemotron 3 Ultra, GLM 5.3 Flash, Qwen 3.7 Flash | Asignación por rol optimizada costo/capacidad |
| **Memoria Corta** | Buffer conversacional | Clase `ShortTermMemory` | Ventana deslizante 20 turns / 8K tokens |
| **Memoria Larga** | Vector + Episódica | DuckDB + VSS (HNSW) | SQL unificado, persistencia, migración 1:1 a pgvector |
| **Embeddings** | Local SBERT | `paraphrase-multilingual-MiniLM-L12-v2` | 384 dims, multilingüe, gratuito, <50ms CPU |
| **RAG** | Pipeline híbrido | DuckDB `<=>` + metadata filters | Recuperación semántica + filtros estructurados |
| **Herramientas** | Functions calling | 6 tools (CRM, RAG, Comms) | Function calling nativo via GLM/OpenRouter |
| **Observabilidad** | Métricas + Dashboard | DuckDB logs + Streamlit | Cero dependencias externas, integrado en app |

### 4.3 Flujo de Datos Principal

```
USER INPUT (Streamlit Chat)
        │
        ▼
┌───────────────────┐
│ RECUPERAR CONTEXTO │  ◄── Embedding query ──► DuckDB VSS (Top-K docs + hechos)
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│   ORQUESTADOR     │  ◄── System Prompt + Historial + Contexto RAG
│  (Nemotron 3U)    │
└─────────┬─────────┘
          │
    ┌─────┴─────┐
    ▼           ▼
[Investigador] [Director] [Redactor]  (condicional según intención)
   (GLM)        (Nemotron)  (Qwen)
    │           │           │
    └─────┬─────┘           │
          ▼                 ▼
   ┌───────────────┐  ┌───────────────┐
   │ EJECUTAR TOOLS│  │ GENERAR OUTPUT│
   │ (consultar,   │  │ (propuesta,   │
   │  actualizar,  │  │  email, etc.) │
   │  notificar)   │  └───────────────┘
   └───────┬───────┘
           ▼
   ┌───────────────┐
   │ GUARDAR MEMORIA│
   │ (Episódica +  │
   │  Semántica)   │
   └───────┬───────┘
           ▼
   RESPUESTA USER (Streamlit)
```

---

## 5. Documentación Técnica y Justificación de Decisiones

### 5.1 Decisiones de Diseño Fundamentales

| # | Decisión | Alternativas Evaluadas | Justificación |
|---|----------|------------------------|---------------|
| 1 | **DuckDB + VSS** vs PostgreSQL/Supabase | PostgreSQL local, Supabase cloud, ChromaDB, LanceDB | Cero infra, RAM mínima, SQL estándar, migración 1:1 a pgvector |
| 2 | **LangGraph** vs CrewAI/Autogen | CrewAI, Autogen, LangChain AgentExecutor | Grafo de estados explícito, ciclos, human-in-the-loop nativo, debugging visual |
| 3 | **OpenRouter Multi-Model** vs Single Provider | Solo OpenAI, solo Anthropic, solo local | Optimización costo/capacidad por rol; modelos gratuitos de alta calidad |
| 3 | **Embeddings Locales (SBERT)** vs API | OpenAI text-embedding-3-small, Cohere, Voyage | Costo cero, privacidad, latencia controlada, suficiente para dominio acotado |
| 4 | **Autonomía Graduada (G/Y/R)** vs Todo Autónomo | Full autonomy, Human-in-the-loop total | Alineación con riesgo negocio: decisiones comerciales sensibles requieren humano |
| 5 | **Streamlit** vs FastAPI+React/Next.js | FastAPI+React, Gradio, Chainlit | Un solo stack Python, dashboard integrado, prototipado en horas no días |

### 5.2 Limitaciones Conocidas y Mitigaciones

| Limitación | Impacto | Mitigación |
|------------|---------|------------|
| **Datos sintéticos** | No valida integraciones reales (Gmail, LinkedIn, Semrush) | Mocks realistas; arquitectura preparada para conectores reales |
| **SBERT 384d vs 1536d** | Menor capacidad semántica vs embeddings grandes | Suficiente para dominio acotado; migración a 1536d trivial (cambiar modelo) |
| **DuckDB single-writer** | No concurrencia alta | MVP single-user; migración a PostgreSQL para producción multi-user |
| **No auth/RBAC** | Seguridad básica | Fuera de alcance EP1; documentado para EP3 |
| **LangGraph debugging** | Complejidad en trazas | Logs estructurados en memoria episódica; observabilidad integrada |

### 5.3 Rastreabilidad de Datos

- **Origen:** Seed script (`scripts/seed_data.py`) → 20 empresas chilenas realistas, 12 docs conocimiento, 7 hechos semánticos
- **Transformación:** Embedding local SBERT → DuckDB VSS HNSW
- **Consumo:** Agentes via RAG pipeline (Top-K + umbral similitud)
- **Generación:** Memoria episódica (logs ejecuciones) → Consolidación semanal a hechos semánticos
- **Auditoría:** Tabla `memoria_episodica` con timestamps, tokens, latencia, modelo, éxito/error

---

## 6. Conclusiones

La solución propuesta para CAVA Estudio integra **agentes LLM especializados**, **RAG híbrido sobre DuckDB+VSS** y **orquestación LangGraph** en una arquitectura ligera, portable y compatible con migración futura a PostgreSQL+pgvector.

**Puntos fuertes:**
- ✅ Costo operativo mínimo (modelos gratuitos OpenRouter + embeddings locales)
- ✅ Arquitectura desacoplada y migrable (SQL estándar, operadores pgvector-compatibles)
- ✅ Autonomía graduada alineada con riesgo comercial real
- ✅ Observabilidad nativa (métricas, logs, dashboard en misma app)

**Próximos pasos (EP2/EP3):**
1. Implementar agentes funcionales con tools reales (EP2)
2. Añadir observabilidad avanzada (Grafana, alertas, trazabilidad distribuida) (EP3)
3. Conectar integraciones reales (Gmail API, LinkedIn, Semrush) cuando haya credenciales
4. Validar con usuario real (Patricio, CAVA) y iterar

---

## 7. Referencias (APA)

1. LangChain Inc. (2024). *LangGraph: Stateful, multi-actor applications with LLMs*. https://github.com/langchain-ai/langgraph
2. DuckDB Labs. (2024). *DuckDB Vector Similarity Search (VSS) Extension*. https://duckdb.org/docs/extensions/vss
3. NVIDIA. (2024). *Nemotron 3 Ultra: 550B parameter reasoning model*. https://www.nvidia.com/en-us/research/nemotron-3-ultra/
4. Z.ai. (2024). *GLM 5.3 Flash: Tool-integrated reasoning model*. https://openrouter.ai/models/z-ai/glm-5.3-flash
5. Alibaba Cloud. (2024). *Qwen 3.7 Flash: Cost-efficient long-context model*. https://openrouter.ai/models/qwen/qwen3.7-flash
6. Reimers, N., & Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. EMNLP-IJCNLP.
7. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS.
8. OpenRouter. (2024). *Unified LLM API Marketplace*. https://openrouter.ai/docs
9. Streamlit Inc. (2024). *Streamlit: Turn data scripts into shareable web apps*. https://streamlit.io
10. Muñoz Catalán, R. (2026). *Análisis Primario CAVA Estudio* (Documentos internos 00-12). Repositorio proyecto.