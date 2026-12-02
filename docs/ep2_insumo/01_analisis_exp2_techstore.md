# ANÁLISIS COMPLETO — EXP 2: TechStore Returns Agent

**Fuente:** `C:\000 - aagencia-agentica-IA\EXP 2_agente-tech-store\techstore-returns-agent-rdmunoz\`  
**Estado:** 100% de los archivos Python y Markdown clave leídos y analizados.  
**Propósito:** Insumo para el desarrollo de EP2 (integración OpenRouter / LLM real) en el proyecto CAVA Agente Comercial.

---

## 1. Arquitectura general

El agente TechStore sigue una arquitectura modular con 7 capas claramente separadas:

| Capa | Componentes | Función |
|------|-------------|---------|
| **Interfaz** | `app.py` (Streamlit) | UI para ingresar pedidos y visualizar resultados |
| **Orquestación** | `agent/core.py` | Orquesta herramientas y planner en flujo adaptativo |
| **Planner** | `agent/planner.py` | Decide acción según 6 reglas de negocio en orden de prioridad |
| **Tools** | `agent/tools/` | 7 herramientas que ejecutan acciones específicas |
| **Memoria** | `agent/memory/` | Corto plazo (LangChain buffer) + largo plazo (SQLite) |
| **RAG / Semántica** | `scripts/index_politicas.py`, ChromaDB | Indexación y búsqueda semántica de políticas y casos |
| **Datos** | `data/` (SQLite) | Pedidos, clientes, historial de decisiones |

### Diagrama de orquestación (mermaid)

```mermaid
flowchart TD
    U[Usuario - Streamlit UI] -->|Solicitud| A[Agente LangChain]
    subgraph AGENTE[Agente]
        A --> P[Planner - reglas de prioridad]
        P -->|decide| T{Selecciona Tool}
    end
    subgraph TOOLS[7 Tools]
        T --> T1[consultar_pedido]
        T --> T2[validar_politica]
        T --> T3[buscar_casos_similares - RAG Chroma]
        T --> T4[calcular_reembolso]
        T --> T5[generar_etiqueta]
        T --> T6[actualizar_crm]
        T --> T7[notificar_cliente]
    end
    subgraph MEM[Memoria]
        M1[(Corto plazo - session buffer)]
        M2[(Largo plazo - SQLite)]
        M3[(Semántica - Chroma)]
    end
    T1 & T2 & T3 --> M2 & M3
    T1 & T2 & T4 & T5 & T6 & T7 --> M1
    T -->|observación| R[Reasoning - LLM]
    R -->|¿resuelto?| D{Decisión}
    D -->|No, más pasos| P
    D -->|Sí, resuelto| F[Respuesta final]
    D -->|Requiere humano| E[Escalar + justificar]
    F & E --> U
```

---

## 2. Configuración centralizada (`config/settings.py`)

**Patrón clave:** Todas las claves API, modelos y umbrales de negocio viven en un solo archivo. No hay "números mágicos" sueltos por el código.

```python
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "techstore.db"
CHROMA_DIR = DATA_DIR / "chroma_db"

# Reglas de negocio (umbrales centralizados)
DIAS_PLAZO = 30
UMBRAL_APROBACION = 100_000
UMBRAL_PREFERENTE = 50_000
UMBRAL_FRAUDE = 3

# LLM
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
```

**Lección para EP2 CAVA:** Crear `config/settings.py` con `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `MODEL_ORQUESTADOR`, `MODEL_INVESTIGADOR`, `MODEL_DIRECTOR`, `MODEL_REDACTOR`, `MODEL_LIGERO`, y umbrales de negocio (score de prioridad, descuentos máximos, etc.).

---

## 3. Verificación de LLM (`scripts/verify_llm.py`)

**Patrón clave:** Script independiente para verificar que el LLM responde antes de ejecutar el agente. Incluye:
- 3 reintentos con espera entre intentos
- Timeout configurado
- Manejo explícito de excepciones (429, 503, etc.)
- `max_retries=0` para desactivar backoff silencioso del SDK

```python
INTENTOS = 3
ESPERA_ENTRE_INTENTOS = 5
llm = ChatGoogleGenerativeAI(model=modelo, timeout=30, max_retries=0)
```

**Lección para EP2 CAVA:** Crear `scripts/verify_llm.py` que verifique conexión a OpenRouter con reintentos, antes de iniciar la app.

---

## 4. Tools — patrones de implementación

Todas las tools usan el decorador `@tool` de LangChain con docstrings en español que describen entrada, salida y propósito.

### 4.1 consultar_pedido
```python
@tool
def consultar_pedido(pedido_id: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT * FROM pedidos WHERE pedido_id = ?", (pedido_id,)).fetchone()
    conn.close()
    if not row:
        return {"error": f"Pedido {pedido_id} no encontrado"}
    pedido = dict(row)
    # Integra memoria larga: historial del cliente
    pedido["historial_cliente"] = obtener_historial(pedido["cliente_id"], limite=3)
    pedido["devoluciones_previas_90d"] = contar_devoluciones_recientes(pedido["cliente_id"])
    return pedido
```
**Innovación:** Integra memoria larga dentro de la tool, no por separado. El agente "recuerda" al cliente automáticamente.

### 4.2 validar_politica
Devuelve `{"elegible": bool, "razon": str, "dias_desde_compra": int}`. Solo informa, no decide.

### 4.3 calcular_reembolso
Devuelve `{"monto": float, "moneda": str}`. Soporta tipo "total" o "parcial".

### 4.4 generar_etiqueta
Devuelve `{"codigo": str, "url": str}` con UUID mock.

### 4.5 actualizar_crm
Devuelve `{"ok": bool, "estado": str}`. Inserta en tabla `historial_cliente`.

### 4.6 notificar_cliente
Devuelve `{"ok": bool, "canal": str}`. Simulado con `print`.

### 4.7 buscar_casos_similares (RAG)
Usa ChromaDB con `lru_cache` para no recargar embeddings. Busca en 2 colecciones: `casos_previos` y `politicas`.

**Lección para EP2 CAVA:** Las 6 tools existentes de CAVA (`consultar_lead`, `actualizar_crm`, `generar_propuesta`, `validar_politica`, `notificar_cliente`, `buscar_casos`) ya siguen un patrón similar, pero pueden mejorarse:
- Agregar integración de memoria larga dentro de `consultar_lead` (como hace TechStore con `consultar_pedido`)
- Usar `@tool` de LangChain con docstrings estructurados
- Agregar `lru_cache` en `buscar_casos` para Chroma/embeddings

---

## 5. Memoria

### 5.1 Corto plazo (`agent/memory/short_term.py`)
Usa `ConversationBufferMemory` de LangChain, guardado en `st.session_state`.

### 5.2 Largo plazo (`agent/memory/long_term.py`)
SQLite con 3 funciones:
- `guardar_decision(cliente_id, pedido_id, decision, monto, motivo)`
- `obtener_historial(cliente_id, limite)`
- `contar_devoluciones_recientes(cliente_id)`

**Lección para EP2 CAVA:** CAVA ya tiene `ShortTermMemory` y `LongTermMemory` más sofisticadas (con embeddings, memoria semántica, consolidación). El patrón de TechStore es más simple pero efectivo. Se puede adoptar la idea de guardar decisiones en cada ejecución de tool.

---

## 6. Planner — 6 reglas de decisión

**Patrón clave:** Función pura, determinista, sin LLM. Recibe un diccionario de estado, devuelve un objeto `Accion(tipo, razon)`. Las reglas se evalúan top-down, se detiene en la primera que se cumple.

```python
@dataclass
class Accion:
    tipo: str
    razon: str

def decidir_accion(estado: dict) -> Accion:
    # Regla 1: no elegible
    if not estado.get("elegible", True):
        return Accion("escalar", estado.get("razon", "No elegible"))
    # Regla 2: monto alto
    if estado.get("monto", 0) > UMBRAL_APROBACION:
        return Accion("solicitar_aprobacion", ...)
    # Regla 3: fraude
    if estado.get("devoluciones_previas", 0) >= UMBRAL_FRAUDE:
        return Accion("escalar_fraude", ...)
    # Regla 4: cliente recurrente + monto bajo
    if estado.get("cliente_recurrente") and estado.get("monto", 0) < UMBRAL_PREFERENTE:
        return Accion("aprobar_preferente", ...)
    # Regla 5: falta info
    if estado.get("falta_info"):
        return Accion("solicitar_info", ...)
    # Regla 6: default
    return Accion("aprobar_estandar", "Caso estándar dentro de política")
```

**Lección para EP2 CAVA:** CAVA ya tiene autonomía Green/Yellow/Red en `actualizar_crm.py`, pero no hay un planner centralizado como este. Se podría crear un `Planner` para CAVA que decida qué sub-agente activar basado en reglas de negocio, en lugar del string matching actual (`"investig" in resp_lower`).

---

## 7. Flujo híbrido (determinístico + LLM)

**Patrón clave:** `procesar_solicitud` ejecuta tools como funciones (sin LLM) para el flujo principal, garantizando trazabilidad. `crear_agente` usa `AgentExecutor` con `create_tool_calling_agent` para preguntas abiertas.

```python
def procesar_solicitud(pedido_id: str, motivo: str = "") -> dict:
    # 1. Triage determinístico (sin LLM)
    pedido = consultar_pedido.invoke({"pedido_id": pedido_id})
    validacion = validar_politica.invoke({"pedido_id": pedido_id})
    estado = construir_estado(pedido, validacion)
    accion = decidir_accion(estado)
    # 2. Ejecutar acciones según decisión
    ...
```

**Lección para EP2 CAVA:** CAVA usa LangGraph con nodos. Se puede mantener LangGraph pero agregar un flujo híbrido: plan determinístico para reglas de negocio críticas, LLM para razonamiento abierto.

---

## 8. Interfaz Streamlit (`app.py`)

**Patrón clave:**
- `st.session_state` para memoria y historial (sobrevive entre re-ejecuciones)
- Sidebar con casos de ejemplo
- Banner de decisión con colores (green/orange/red/blue)
- Expander con "Razonamiento del agente (trace)" mostrando JSON completo
- Expander con "Memoria recuperada del cliente"
- Historial de sesión como dataframe
- Exportación a PDF con `export_reportes.py` (reportlab)

**Lección para EP2 CAVA:** El chat de CAVA ya existe (`chat.py`) pero puede mejorarse con:
- Banner de decisión con colores por agente activo
- Expander de trace/razonamiento
- Exportación a PDF de conversaciones
- Casos de ejemplo en sidebar

---

## 9. Pruebas (17 tests, 100% pasando)

| Tipo | Cantidad | Archivo |
|------|----------|---------|
| Tools | 3 | `tests/test_tools.py` |
| Planner | 6 | `tests/test_planner.py` |
| End-to-end | 4 | `tests/test_e2e.py` |
| **Total** | **13+** | |

**Fixture clave:** `conftest.py` recrea la base de datos antes de cada sesión de pytest para que los tests sean repetibles.

```python
@pytest.fixture(scope="session", autouse=True)
def base_de_datos_limpia():
    subprocess.run([sys.executable, "-m", "scripts.seed_data"], cwd=RAIZ, check=True)
```

**Lección para EP2 CAVA:** CAVA ya tiene tests, pero necesitan ampliarse para cubrir LLM real, planner, y flujo E2E con OpenRouter.

---

## 10. Documentación y alcance

- `docs/alcance.md`: Qué SÍ y qué NO hace el agente
- `docs/tools.md`: Contratos de las 7 tools (entrada → salida → regla que activa)
- `docs/reglas.md`: 6 reglas de decisión con prioridad
- `docs/modelos.md`: Referencia de modelos y cuotas
- `docs/flujo.md`: Diagrama mermaid + tabla regla → salida → tools
- `README.md`: Instalación, ejemplos, declaración de uso de IA

**Lección para EP2 CAVA:** Crear `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md` para el agente CAVA.

---

## 11. Limitaciones identificadas (oportunidades para EP2)

1. **No hay LLM real integrado** en el flujo principal (usa tools determinísticas). El `crear_agente` con Gemini existe pero no se usa en `procesar_solicitud`.
2. **No hay streaming** de respuesta del LLM.
3. **No hay rastreo de tokens ni costo** por ejecución.
4. **No hay manejo de errores de API** (429, rate limits) en el flujo principal.
5. **No hay observabilidad estructurada** (solo `print` en notificar_cliente).

---

## 12. Resumen: qué aplicar de EXP 2 a EP2 CAVA

| Elemento EXP 2 | Aplicación en EP2 CAVA |
|----------------|------------------------|
| `config/settings.py` | Crear con OPENROUTER_API_KEY, modelos por rol, umbrales de negocio |
| `scripts/verify_llm.py` | Crear para verificar OpenRouter antes de iniciar |
| Tools con `@tool` + docstrings | Refactorizar 6 tools de CAVA con este patrón |
| Integración memoria larga en `consultar_lead` | Agregar historial de cliente dentro de `consultar_lead` |
| Planner con reglas top-down | Crear planner para CAVA que decida sub-agente por reglas de negocio |
| Flujo híbrido (determinístico + LLM) | Mantener LangGraph pero agregar flujo determinístico para reglas críticas |
| `st.session_state` para historial | Ya existe en chat.py, potenciar |
| Banner de decisión + trace expander | Agregar a `chat.py` |
| Exportación a PDF | Agregar a chat.py con reportlab |
| Tests por tool/planner/E2E | Ampliar tests de CAVA |
| `docs/alcance.md`, `docs/tools.md`, `docs/reglas.md` | Crear para CAVA |
