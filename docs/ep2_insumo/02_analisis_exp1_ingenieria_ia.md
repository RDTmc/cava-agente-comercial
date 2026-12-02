# ANÁLISIS COMPLETO — EXP 1: Ingeniería de Soluciones IA

**Fuente:** `C:\000 - aagencia-agentica-IA\EXP 1_ingenieria-de-soluciones-IA\`  
**Estado:** ~20-25% de archivos leídos (READMEs, presentaciones, y algunos .py clave). Los notebooks (.ipynb) no se leyeron en detalle por ser JSON complejo.  
**Propósito:** Insumo para el desarrollo de EP2 en el proyecto CAVA Agente Comercial.

---

## 1. Estructura temática del curso

EXP 1 está organizado por RA (Resultados de Aprendizaje) e IL (Unidades de Aprendizaje):

| RA | IL | Tema | Archivos clave leídos |
|----|----|------|----------------------|
| RA1 | IL1.1 | Fundamentos de modelos y APIs | `2-langchain_model_api-openrouter.ipynb` (parcial) |
| RA1 | IL1.2 | Prompting (zero-shot, few-shot, CoT) | READMEs |
| RA1 | IL1.3 | RAG y embeddings | READMEs, `1-basic-rag.py`, `2-text-chunking.py` |
| RA1 | IL1.4 | Evaluación RAG y LangSmith | READMEs, presentaciones |
| RA2 | IL2.1 | Fundamentos de agentes y function calling | READMEs, presentaciones, notebooks (no leídos) |
| RA2 | IL2.2 | Memoria en agentes | READMEs, presentaciones, notebooks (no leídos) |
| RA2 | IL2.3 | Planificación y orquestación multi-agente | `1-basic_planning.py`, `1-langchain_planning.py`, `1-planning-strategies.py`, `2-crewai_orchestration.py`, `2-multiagent_orchestration.py` |
| RA2 | IL2.4 | Arquitectura y buenas prácticas | `1-architecture_example.py`, `2-best_practices.py` |
| RA3 | IL3.1 | Observabilidad y métricas | `1-observability_tools.py` |
| RA3 | IL3.2 | Trazabilidad y análisis de logs | `1-traceability_analysis.py` |
| RA3 | IL3.3 | Seguridad y ética | `1-security_ethics.py` |
| RA3 | IL3.4 | Escalabilidad y sostenibilidad | `1-scalability_sustainability.py` |

---

## 2. Archivos Python clave de EXP 1 — análisis detallado

### 2.1 Planificación — `RA2/IL2.3/1-planning-strategies.py` (383 líneas)

**Este es el archivo más relevante para EP2.** Implementa 3 estrategias de planificación como clases abstractas:

#### `Planner` (clase base abstracta)
- `create_plan(goal, context) -> Plan`
- `execute_plan(plan) -> bool`
- `get_plan_status(plan) -> dict`

#### `HierarchicalPlanner`
- Descompone objetivo en sub-objetivos por niveles de abstracción (high/medium/low)
- Ejecuta pasos por orden de prioridad

#### `ReactivePlanner`
- Reglas reactivas: `condition(state) -> action(state)`
- Actualiza estado del entorno con `update_state(new_state)`
- Evalúa reglas en cada paso

#### `GoalOrientedPlanner`
- Planificación hacia atrás (backward planning)
- Acciones con precondiciones y efectos
- Encuentra acción que logre cada objetivo

**Lección para EP2 CAVA:** CAVA ya tiene un `Planner` en `src/agent/planner.py`, pero es más simple (planes predefinidos por tipo de tarea). Se puede enriquecer con:
- Estrategia jerárquica para descomponer objetivos complejos
- Reglas reactivas para responder a cambios en el pipeline
- Planificación hacia atrás para objetivos con precondiciones

### 2.2 Orquestación multi-agente — `RA2/IL2.3/2-crewai_orchestration.py`

Patrón CrewAI: dos agentes (Investigador + Redactor) con tareas y contexto compartido. La tarea de redacción recibe contexto de la tarea de investigación.

**Lección para EP2 CAVA:** CAVA ya tiene 4 sub-agentes (orquestador, investigador, director_comercial, redactor) en LangGraph. El patrón CrewAI de "tarea con contexto de tarea previa" se puede aplicar para que el redactor reciba el output del investigador de forma estructurada.

### 2.3 Arquitectura — `RA2/IL2.4/1-architecture_example.py`

Patrón simple: `MainAgent` que recibe una pregunta y delega a una herramienta. Documentación incluida como comentarios al final del archivo.

**Lección para EP2 CAVA:** Cada archivo de CAVA debería incluir documentación de arquitectura al final (componentes, flujo, responsabilidades).

### 2.4 Buenas prácticas — `RA2/IL2.4/2-best_practices.py`

```
- Usa nombres claros para tus clases y funciones.
- Documenta cada función con docstrings.
- Separa la lógica del agente y las herramientas.
- Usa control de versiones (Git).
- Escribe ejemplos de uso en el archivo principal.
```

---

## 3. Observabilidad — `RA3/IL3.1/1-observability_tools.py`

```python
import logging
import time

class Agent:
    def __init__(self):
        self.counter = 0

    def act(self, message):
        start = time.time()
        logging.info(f"Recibido mensaje: {message}")
        self.counter += 1
        response = f"Respuesta #{self.counter} a: {message}"
        duration = time.time() - start
        logging.info(f"Duración de respuesta: {duration:.4f} segundos")
        return response
```

**Lección para EP2 CAVA:** CAVA ya tiene `obtener_estadisticas()` en `core.py` que lee de `memoria_episodica`, pero los tokens y latencia están hardcodeados a 0. Se debe:
- Medir `time.time()` antes/después de cada llamada al LLM
- Extraer `usage_metadata` de la respuesta de `ChatOpenAI`
- Loggear cada ejecución con `logging.info`

---

## 4. Trazabilidad — `RA3/IL3.2/1-traceability_analysis.py`

```python
import logging
logging.basicConfig(filename='agent.log', level=logging.INFO)

class TraceableAgent:
    def act(self, message):
        logging.info(f"Mensaje recibido: {message}")
        return f"Procesado: {message}"
```

**Lección para EP2 CAVA:** CAVA ya guarda en `memoria_episodica` (DuckDB). Se puede agregar logging a archivo para trazabilidad adicional.

---

## 5. Seguridad y ética — `RA3/IL3.3/1-security_ethics.py`

```python
def safe_eval(expression):
    allowed = set('0123456789+-*/(). ')
    if not set(expression) <= allowed:
        return "Expresión no permitida."
```

```python
class EthicalAgent:
    def answer(self, question):
        if "hackear" in question.lower():
            return "No puedo ayudar con esa solicitud."
```

**Lección para EP2 CAVA:** CAVA ya tiene `validar_politica` para descuentos y alcance. Se puede agregar:
- Validación de entrada del usuario (no permitir inyección SQL, comandos peligrosos)
- Filtro de contenido ético (no ayudar con actividades ilegales)

---

## 6. Escalabilidad y sostenibilidad — `RA3/IL3.4/1-scalability_sustainability.py`

Recomendaciones:
- Usa logs para monitorear el rendimiento.
- Divide el sistema en componentes pequeños (microservicios).
- Usa colas de mensajes para tareas concurrentes.
- Documenta y automatiza los despliegues.
- Monitorea el consumo de recursos y ajusta según demanda.

**Lección para EP2 CAVA:** Mantener la arquitectura modular de CAVA (tools separadas, agente por rol) facilita escalabilidad. Agregar logs y monitoreo de tokens/costo.

---

## 7. OpenRouter + LangChain — `RA1/IL1.1/2-langchain_model_api-openrouter.ipynb` (parcial)

Patrón de configuración:
```python
import os
from dotenv import load_dotenv
from getpass import getpass

load_dotenv()

if not os.environ.get("OPENROUTER_API_KEY"):
    clave = getpass("OPENROUTER_API_KEY")
    os.environ["OPENROUTER_API_KEY"] = clave
```

**Lección para EP2 CAVA:** CAVA ya tiene `_crear_llm` en `core.py` que usa `ChatOpenAI` con `base_url` de OpenRouter. Solo falta activarlo (`test_mode=False`) y leer configuración de `config/settings.py`.

---

## 8. Resumen: hallazgos de EXP 1 aplicables a EP2 CAVA

| Hallazgo EXP 1 | Aplicación en EP2 CAVA |
|----------------|------------------------|
| Estrategias de planificación (jerárquica, reactiva, goal-oriented) | Enriquecer `src/agent/planner.py` |
| Orquestación CrewAI (tarea con contexto de tarea previa) | Mejorar flujo entre investigador → redactor |
| Arquitectura documentada en cada archivo | Agregar docs de arquitectura a módulos CAVA |
| Observabilidad con logging + time | Medir latencia y tokens reales en `core.py` |
| Trazabilidad con logging a archivo | Agregar logging estructurado |
| Seguridad (validación de entrada) | Agregar validación de entrada en tools de CAVA |
| Escalabilidad (componentes pequeños, logs) | Mantener modularidad, agregar métricas |
| OpenRouter + `.env` + `ChatOpenAI` | Ya existe en CAVA, solo activar |
