# CAVA Agente Comercial — Sistema de Agentes IA para Gestión Comercial

[![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)](https://python.org)
[![DuckDB](https://img.shields.io/badge/DuckDB-VSS-yellow?logo=duckdb&logoColor=white)](https://duckdb.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-Orquestaci%C3%B3n-green?logo=langchain&logoColor=white)](https://github.com/langchain-ai/langgraph)
[![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-red?logo=streamlit&logoColor=white)](https://streamlit.io)
[![OpenTelemetry](https://img.shields.io/badge/Observabilidad-OpenTelemetry-blueviolet?logo=opentelemetry&logoColor=white)](https://opentelemetry.io)
[![Tests](https://img.shields.io/badge/tests-81%20passing-brightgreen?logo=pytest&logoColor=white)](tests)
[![Licencia](https://img.shields.io/badge/licencia-acad%C3%A9mica-lightgrey)](#-licencia-y-créditos)

Sistema de agentes inteligentes para **CAVA Estudio** (agencia chilena de Branding/Packaging) que automatiza investigación de leads, gestión de pipeline comercial y generación de propuestas usando **LLMs + RAG + Orquestación LangGraph**.

> **Aviso:** este repositorio contiene el **código, la documentación técnica y la evidencia de pruebas**. Los **informes académicos** (EP1/EP2/EP3) se mantienen **fuera del repositorio** por su carácter evaluativo.

---

## <img src="https://api.iconify.design/mdi/target.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Objetivo

Resolver el problema de **herramientas desconectadas y procesos manuales** en CAVA Estudio mediante un ecosistema de agentes IA especializados que:

- <img src="https://api.iconify.design/mdi/magnify.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Investigan** leads automáticamente (empresa, industria, competidores, problemas)
- <img src="https://api.iconify.design/mdi/view-kanban.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Orquestan** el pipeline comercial con autonomía graduada (Green/Yellow/Red)
- <img src="https://api.iconify.design/mdi/pencil.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Generan** propuestas y emails personalizados desde plantillas
- <img src="https://api.iconify.design/mdi/brain.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Aprenden** de cada interacción (memoria episódica + semántica)
- <img src="https://api.iconify.design/mdi/chart-line.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Miden** todo (latencia, tokens, éxito, calidad) con observabilidad integrada

---

## <img src="https://api.iconify.design/mdi/sitemap.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Arquitectura

```
┌─────────────────────────────────────────────────────────────────┐
│  STREAMLIT APP (Chat + Dashboard Pipeline + Métricas + CRM)     │
├─────────────────────────────────────────────────────────────────┤
│  LANGGRAPH ORQUESTACIÓN                                         │
│  ┌──────────┐  ┌────────────┐  ┌──────────────┐  ┌──────────┐   │
│  │Orquest.  │─▶│Investigador│  │Director Com. │  │Redactor  │   │
│  └──────────┘  └────────────┘  └──────────────┘  └──────────┘   │
├─────────────────────────────────────────────────────────────────┤
│  MEMORIA                                                        │
│  ┌──────────────┐  ┌──────────────────┐  ┌──────────────────┐   │
│  │ Corto Plazo  │  │ Largo Plazo      │  │ Episódica        │   │
│  │ (buffer de   │  │ (DuckDB + VSS    │  │ (logs de ejecuc. │   │
│  │  turnos)     │  │  HNSW coseno)    │  │  tokens/latencia)│   │
│  └──────────────┘  └──────────────────┘  └──────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│  DATOS (DuckDB + VSS) — compatible 1:1 con PostgreSQL + pgvector │
│  ┌─────────┐ ┌──────────┐ ┌────────────┐ ┌─────────────────┐    │
│  │ CRM     │ │ Vector   │ │ Memoria    │ │ Plantillas/     │    │
│  │ Tables  │ │ Tables   │ │ Semántica  │ │ SOPs/Casos      │    │
│  └─────────┘ └──────────┘ └────────────┘ └─────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

---

## <img src="https://api.iconify.design/mdi/robot.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Agentes y Modelos (OpenRouter)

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

## <img src="https://api.iconify.design/mdi/database.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Base de Datos: DuckDB + VSS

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

## <img src="https://api.iconify.design/mdi/rocket-launch.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Inicio Rápido

### Prerrequisitos
- Python 3.11+
- Cuenta OpenRouter (gratis) -> [API Key](https://openrouter.ai/keys)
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
1. <img src="https://api.iconify.design/mdi/chat.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Chat con Agente** — Interacción multi-agente con contexto de oportunidad
2. <img src="https://api.iconify.design/mdi/view-dashboard.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Dashboard Pipeline** — Kanban visual, métricas, top oportunidades
3. <img src="https://api.iconify.design/mdi/chart-box.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Métricas Agentes** — Latencia, tokens, tasa de éxito y panel de evaluación
4. <img src="https://api.iconify.design/mdi/database-search.svg?color=%236b7280&width=18&height=18" width="18" height="18" alt="" /> **Explorar CRM** — Navegar empresas, contactos, oportunidades y documentos

---

## <img src="https://api.iconify.design/mdi/chat-processing.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Ejemplos de Uso en Chat

```
Usuario: "Investiga la empresa TechFood Chile para primer contacto"
-> Activa Investigador -> consulta CRM + busca casos similares -> retorna preestudio JSON

Usuario: "Genera propuesta branding para oportunidad #3"
-> Activa Redactor -> usa plantilla + variables CRM -> guarda propuesta v1 en BD

Usuario: "¿Cómo va el pipeline hoy?"
-> Activa Director Comercial -> revisa oportunidades -> sugiere acciones (Green/Yellow/Red)

Usuario: "Envía seguimiento a oportunidad #5 por email"
-> Valida autonomía -> pide confirmación (acción sensible) -> registra actividad en CRM
```

---

## <img src="https://api.iconify.design/mdi/clipboard-check.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Testing y evaluación

```bash
# Tests unitarios + integración + E2E (81 tests)
pytest tests/ -q

# Suites de evaluación (requieren detener el servidor por el lock de DuckDB)
python scripts/evaluar_bateria.py            # 20 preguntas (precisión/latencia/consistencia)
python scripts/evaluar_golden.py             # Golden Dataset (166 casos)
python scripts/juez_llm.py --calibrar        # calibración del juez LLM
python scripts/juez_llm.py                   # faithfulness / relevance + cola humana
python scripts/chaos_resilience.py           # 429/503, timeout BD, distractores, drift
python scripts/adversarial_injection.py      # inyección indirecta en documentos
python scripts/tool_injection.py             # inyección por tools / memoria semántica
python scripts/multiturn_tests.py            # conversación multi-turno
python scripts/ci_gate.py                    # gate de calidad (exit != 0 bloquea)
python scripts/alertas_observabilidad.py     # alertas (p95>5s, TTFT, tokens, tools)
python scripts/generar_figuras.py            # figuras (se generan fuera del repo)
```

El marco completo de evaluación está en `docs/plan_pruebas_avanzado.md`.

---

## <img src="https://api.iconify.design/mdi/file-tree.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Estructura del Proyecto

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
│   ├── generar_figuras.py       # figuras (salida fuera del repo)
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
└── docs/                        # Documentación técnica y evidencias (JSON)
```

---

## <img src="https://api.iconify.design/mdi/school.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Evaluaciones (EP1/EP2/EP3)

| Evaluación | Estado | Entregable |
|------------|--------|------------|
| **EP1** Diseño Solución LLM+RAG | Completado | repo base |
| **EP2** Agente Funcional | Completado | código funcional + tests |
| **EP3** Observabilidad | Completado | dashboard Streamlit + documentación técnica en `docs/` |

Cada parcial es **acumulativo**: EP2 extiende EP1, EP3 extiende EP2.
Los informes escritos (EP1/EP2/EP3) se mantienen **fuera del repositorio**.

---

## <img src="https://api.iconify.design/mdi/cog.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Configuración Avanzada

### Cambiar Modelos (`.env`)
```bash
MODEL_ORQUESTADOR=z-ai/glm-5.3-flash
MODEL_INVESTIGADOR=z-ai/glm-5.3-flash
MODEL_REDACTOR=qwen/qwen3.7-flash
MODEL_LIGERO=nvidia/nemotron-3.5-lightning:free
MODEL_FALLBACK=z-ai/glm-5.3-flash
```

### Embeddings
Por defecto: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dims, multilingüe).
Para mayor calidad (costo CPU): cambiar a `intfloat/multilingual-e5-base` (768 dims) en `src/rag/embeddings.py`.

### Migración a PostgreSQL + pgvector
```sql
-- 1. Crear extensión
CREATE EXTENSION vector;

-- 2. Tablas CRM: id SERIAL -> BIGSERIAL, defaults iguales
-- 3. Tablas vectoriales: embedding FLOAT[384] -> vector(384)
-- 4. Índices: USING hnsw (embedding vector_cosine_ops) WITH (m=16, ef_construction=64)
-- 5. Consultas: embedding <=> $1 (IDÉNTICO en DuckDB y pgvector)
```

---

## <img src="https://api.iconify.design/mdi/license.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Licencia y Créditos

Proyecto académico — Evaluaciones Parciales 1, 2, 3 (Ingeniería de Soluciones IA).
Caso organizacional: **CAVA Estudio** (Chile).

---

## <img src="https://api.iconify.design/mdi/source-pull.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Contribuir

1. Fork del repo
2. Rama: `feat/nueva-funcionalidad` o `fix/bug-descripcion` (commits en español)
3. PR con descripción clara
4. Tests pasando (`pytest tests/`)

---

## <img src="https://api.iconify.design/mdi/email.svg?color=%236b7280&width=22&height=22" width="22" height="22" alt="" /> Contacto

**Rodrigo Muñoz Catalán** — [GitHub](https://github.com/RDTmc)
