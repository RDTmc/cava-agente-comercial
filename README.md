# CAVA Agente Comercial — Sistema de Agentes IA para Gestión Comercial

[![Python](https://img.shields.io/badge/Python-3.13-blue)](https://python.org)
[![DuckDB](https://img.shields.io/badge/DuckDB-1.1-yellow)](https://duckdb.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2-green)](https://github.com/langchain-ai/langgraph)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35-red)](https://streamlit.io)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-Multi--Model-orange)](https://openrouter.ai)

Sistema de agentes inteligentes para **CAVA Estudio** (agencia chilena de Branding/Packaging) que automatiza investigación de leads, gestión de pipeline comercial y generación de propuestas usando **LLMs + RAG + Orquestación LangGraph**.

---

## 🎯 Objetivo

Resolver el problema de **herramientas desconectadas y procesos manuales** en CAVA Estudio mediante un ecosistema de agentes IA especializados que:
- 🔍 **Investigan** leads automáticamente (empresa, industria, competidores, problemas)
- 📋 **Orquestan** el pipeline comercial con autonomía graduada (Green/Yellow/Red)
- ✍️ **Generan** propuestas y emails personalizados desde plantillas
- 🧠 **Aprenden** de cada interacción (memoria episódica + semántica)
- 📊 **Miden** todo (latencia, tokens, éxito, costos) con observabilidad integrada

---

## 🏗️ Arquitectura

```
┌─────────────────────────────────────────────────────────────────┐
│  STREAMLIT APP (Chat + Dashboard Pipeline + Métricas + CRM)    │
├─────────────────────────────────────────────────────────────────┤
│  LANGGRAPH ORQUESTACIÓN                                        │
│  ┌──────────┐  ┌────────────┐  ┌──────────────┐  ┌──────────┐  │
│  │Orquest.  │─▶│Investigador│  │Director Com. │  │Redactor  │  │
│  │(Nemotron)│  │  (GLM)     │  │  (Nemotron)  │  │  (Qwen)  │  │
│  └──────────┘  └────────────┘  └──────────────┘  └──────────┘  │
├─────────────────────────────────────────────────────────────────┤
│  MEMORIA                                                        │
│  ┌──────────────┐  ┌──────────────────┐  ┌──────────────────┐  │
│  │ Corto Plazo  │  │ Largo Plazo      │  │ Episódica        │  │
│  │ (Buffer 20   │  │ (DuckDB + VSS    │  │ (Logs ejecuc.    │  │
│  │  turns/8K tk)│  │  HNSW coseno)    │  │  tokens, latencia)│  │
│  └──────────────┘  └──────────────────┘  └──────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│  DATOS (DuckDB + VSS) — Compatible 1:1 con PostgreSQL + pgvector│
│  ┌─────────┐ ┌──────────┐ ┌────────────┐ ┌─────────────────┐   │
│  │ CRM     │ │ Vector   │ │ Memoria    │ │ Plantillas/     │   │
│  │ Tables  │ │ Tables   │ │ Semántica  │ │ SOPs/Casos      │   │
│  └─────────┘ └──────────┘ └────────────┘ └─────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🤖 Agentes y Modelos (OpenRouter)

| Agente | Modelo (por defecto en `.env`) | Rol |
|--------|--------|-----|
| **Orquestador** | `z-ai/glm-5.3-flash` | Routing, razonamiento, coordinación |
| **Investigador** | `z-ai/glm-5.3-flash` | Tools calling, JSON schemas, investigación |
| **Director Comercial** | `z-ai/glm-5.3-flash` | Decisiones pipeline, autonomía G/Y/R |
| **Redactor** | `qwen/qwen3.7-flash` | Generación de documentos largos |
| **Ligero / Juez (evaluación)** | configurable (`MODEL_LIGERO`) | Tareas rápidas, juez LLM |

> Todos los modelos corren en la nube (OpenRouter). **Cero GPU local requerida.**
> Los modelos se configuran por variable de entorno (`.env`); ver `config/settings.py`.

---

## 🗄️ Base de Datos: DuckDB + VSS

- **Cero Docker / Cero servicios** — Archivo único `data/cava.duckdb` (~50 MB)
- **RAM mínima** — ~50-100 MB total
- **SQL compatible 1:1 con pgvector** — Operador `<=>` (coseno), tipo `FLOAT[n]`, índices HNSW
- **Migración futura trivial** — Cambiar `CREATE TABLE ... embedding FLOAT[384]` → `embedding vector(384)` + `CREATE EXTENSION vector`

**Tablas principales:**
- `empresas`, `contactos`, `oportunidades`, `actividades`, `propuestas` (CRM)
- `documentos_conocimiento`, `memoria_semantica` (RAG vectorial HNSW)
- `memoria_episodica` (logs de ejecuciones para observabilidad)
- `plantillas` (propuestas, emails, casos de estudio)

---

## 🚀 Inicio Rápido

### Prerrequisitos
- Python 3.11+
- Cuenta OpenRouter (gratis) → [API Key](https://openrouter.ai/keys)
- 12 GB RAM (funciona en 8 GB)

### Instalación

```bash
# 1. Clonar repo
git clone https://github.com/RDTmc/cava-agente-comercial.git
cd cava-agente-comercial

# 2. Crear entorno virtual
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar variables de entorno
cp .env.example .env
# Editar .env y agregar tu OPENROUTER_API_KEY

# 5. Inicializar BD + datos sintéticos
python scripts/seed_data.py

# 6. Lanzar app Streamlit
streamlit run streamlit_app/app.py
```

La app abre en `http://localhost:8501` con 4 pestañas:
1. **💬 Chat con Agente** — Interacción multi-agente con contexto de oportunidad
2. **📊 Dashboard Pipeline** — Kanban visual, métricas, top oportunidades
3. **📈 Métricas Agentes** — Latencia, tokens, tasa éxito por agente
4. **🔍 Explorar CRM** — Navegar empresas, contactos, oportunidades, docs

---

## 💬 Ejemplos de Uso en Chat

```
Usuario: "Investiga la empresa TechFood Chile para primer contacto"
→ Activa Investigador → consulta CRM + busca casos similares → retorna preestudio JSON

Usuario: "Genera propuesta branding para oportunidad #3"
→ Activa Redactor → usa plantilla + variables CRM → guarda propuesta v1 en BD

Usuario: "¿Cómo va el pipeline hoy?"
→ Activa Director Comercial → revisa oportunidades → sugiere acciones (Green/Yellow/Red)

Usuario: "Envía seguimiento a oportunidad #5 por email"
→ Valida autonomía (Green) → notificar_cliente → registra actividad en CRM
```

---

## 🧪 Testing y evaluación

```bash
# Tests unitarios + integración + E2E (81 tests)
pytest tests/ -q

# Suites de evaluación EP3 (requieren detener el servidor por el lock de DuckDB)
python scripts/evaluar_bateria.py            # 20 preguntas (precisión/latencia/consistencia)
python scripts/evaluar_golden.py             # Golden Dataset (166 casos)
python scripts/juez_llm.py --calibrar        # calibración del juez LLM
python scripts/juez_llm.py                   # faithfulness / relevance + cola humana
python scripts/chaos_resilience.py           # 429/503, timeout BD, distractores, drift
python scripts/adversarial_injection.py      # inyección indirecta en documentos
python scripts/tool_injection.py             # inyección por tools / memoria semántica
python scripts/multiturn_tests.py            # conversación multi-turno
python scripts/ci_gate.py                    # gate de calidad (exit != 0 bloquea)
python scripts/generar_figuras.py            # figuras del informe (informes/figuras/)
```

Ver `docs/plan_pruebas_avanzado.md` para el marco completo de evaluación.

---

## 📁 Estructura del Proyecto

```
cava-agente-comercial/
├── .env.example                 # Variables de entorno (copiar a .env)
├── requirements.txt             # Dependencias Python
├── data/
│   ├── schema.sql               # Esquema DuckDB + VSS (compatible pgvector)
│   └── cava.duckdb              # BD generada (gitignored)
├── scripts/
│   ├── seed_data.py             # Genera 21 empresas + 12 docs + hechos + CRM
│   ├── evaluar_bateria.py       # batería de 20 preguntas
│   ├── evaluar_golden.py        # Golden Dataset (166 casos)
│   ├── juez_llm.py              # juez LLM (faithfulness/relevance)
│   ├── chaos_resilience.py      # caos y degradación
│   ├── adversarial_injection.py # inyección indirecta (documentos)
│   ├── tool_injection.py        # inyección (tools/memoria)
│   ├── multiturn_tests.py       # conversación multi-turno
│   ├── ci_gate.py               # gate de CI/CD
│   ├── generar_figuras.py       # figuras del informe
│   └── analizar_observabilidad.py  # análisis de spans
├── src/
│   ├── agent/
│   │   ├── core.py              # CAVAAgent + LangGraph StateGraph
│   │   ├── planner.py           # Planificador adaptativo (Plan/PlanStep)
│   │   ├── security_filter.py   # Filtro de seguridad (entrada)
│   │   ├── observability.py     # Spans OpenInference (AGENT/LLM/TOOL/RETRIEVER)
│   │   └── memory/
│   │       ├── short_term.py    # Buffer conversacional (ventana deslizante)
│   │       └── long_term.py     # Semántica (HNSW) + Episódica (logs)
│   ├── rag/
│   │   ├── database.py          # CAVADatabase wrapper DuckDB
│   │   └── embeddings.py        # SBERT local (paraphrase-multilingual-MiniLM-L12-v2, 384d)
│   └── tools/                   # 9 Tools function-calling
│       ├── consultar_lead.py · actualizar_crm.py · generar_propuesta.py
│       ├── validar_politica.py · notificar_cliente.py · buscar_casos.py
│       └── exportar_csv.py (export/import) · calcular_score_lead.py
├── streamlit_app/
│   └── app.py                   # Chat + Dashboard + Métricas + CRM Explorer
├── tests/                       # 81 tests (agent, planner, tools, memory)
├── informes/
│   ├── ep3_observabilidad.md    # Informe EP3
│   └── figuras/                 # Figuras del informe (PNG)
└── docs/                        # Documentación técnica y evidencias (JSON)
```

---

## 📋 Evaluaciones (EP1/EP2/EP3)

| Evaluación | Estado | Entregable |
|------------|--------|------------|
| **EP1** Diseño Solución LLM+RAG | ✅ Completado | repo base |
| **EP2** Agente Funcional | ✅ Completado | código funcional + tests |
| **EP3** Observabilidad | ✅ Completado | dashboard Streamlit + `informes/ep3_observabilidad.md` |

Cada parcial es **acumulativo**: EP2 extiende EP1, EP3 extiende EP2.

---

## 🔧 Configuración Avanzada

### Cambiar Modelos (`.env`)
```bash
MODEL_ORQUESTADOR=nvidia/nemotron-3-ultra-550b-a55b:free
MODEL_INVESTIGADOR=z-ai/glm-5.3-flash
MODEL_RAG=qwen/qwen3.7-flash
MODEL_LIGERO=nvidia/nemotron-3.5-lightning:free
MODEL_TESTS=openai/gpt-oss-20b
```

### Embeddings
Por defecto: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dims, multilingüe).
Para mayor calidad (costo CPU): cambiar a `intfloat/multilingual-e5-base` (768 dims) en `src/rag/embeddings.py`.

### Migración a PostgreSQL + pgvector
```sql
-- 1. Crear extensión
CREATE EXTENSION vector;

-- 2. Tablas CRM: id SERIAL → BIGSERIAL, defaults iguales
-- 3. Tablas vectoriales: embedding FLOAT[384] → vector(384)
-- 4. Índices: USING hnsw (embedding vector_cosine_ops) WITH (m=16, ef_construction=64)
-- 5. Consultas: embedding <=> $1 (IDÉNTICO en DuckDB y pgvector)
```

---

## 📄 Licencia y Créditos

Proyecto académico — Evaluaciones Parciales 1, 2, 3 (Ingeniería de Soluciones IA).
Basado en materiales del curso (`EXP 1_ingenieria-de-soluciones-IA`, `EXP 2_agente-tech-store`).
Caso organizacional real: **CAVA Estudio** (Chile).

---

## 🤝 Contribuir

1. Fork del repo
2. Rama: `feat/nueva-funcionalidad` o `fix/bug-descripcion` (commits en español)
3. PR con descripción clara
4. Tests pasando (`pytest tests/`)

---

## 📞 Contacto

**Rodrigo Muñoz Catalán** — [GitHub](https://github.com/RDTmc) — rodrigo.munoz@ejemplo.cl