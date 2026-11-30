"""
Núcleo del Agente CAVA - Orquestación principal con LangGraph.
Define el grafo de estados y la lógica de transición entre agentes.
"""

from typing import Dict, Any, List, Optional, Literal
from dataclasses import dataclass, field
from datetime import datetime
import json
import uuid
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
import os
from dotenv import load_dotenv

from src.rag.database import get_db, CAVADatabase
from src.rag.embeddings import get_embeddings
from src.agent.planner import Planner, PlanStep
from src.agent.memory.short_term import ShortTermMemory
from src.agent.memory.long_term import LongTermMemory
from src.tools import (
    consultar_lead, actualizar_crm, generar_propuesta,
    validar_politica, notificar_cliente, buscar_casos
)

load_dotenv()


@dataclass
class AgentState:
    """Estado compartido del grafo de agentes."""
    # Input
    mensaje_usuario: str = ""
    lead_id: Optional[int] = None
    oportunidad_id: Optional[int] = None

    # Contexto y memoria
    historial_mensajes: List[BaseMessage] = field(default_factory=list)
    contexto_recuperado: List[Dict] = field(default_factory=list)
    hechos_relevantes: List[Dict] = field(default_factory=list)

    # Planificación
    plan_actual: List[PlanStep] = field(default_factory=list)
    paso_actual_idx: int = 0

    # Resultados de herramientas
    resultados_tools: Dict[str, Any] = field(default_factory=dict)

    # Control de flujo
    agente_activo: str = "orquestador"
    requiere_aprobacion_humano: bool = False
    tarea_completada: bool = False
    error: Optional[str] = None

    # Metadatos de ejecución
    tokens_usados: int = 0
    latencia_inicio: Optional[datetime] = None


class CAVAAgent:
    """
    Agente principal CAVA - Orquestador comercial con múltiples sub-agentes.
    Usa LangGraph para gestión de estado y planificación adaptativa.
    """

    def __init__(self, db: CAVADatabase = None):
        self.db = db or get_db()
        self.embeddings = get_embeddings()
        self.planner = Planner(self.db, self.embeddings)
        self.memoria_corta = ShortTermMemory()
        self.memoria_larga = LongTermMemory(self.db, self.embeddings)

        # Configurar LLMs por rol (OpenRouter compatible OpenAI)
        self.llms = {
            "orquestador": self._crear_llm("MODEL_ORQUESTADOR", "nvidia/nemotron-3-ultra-550b-a55b:free"),
            "investigador": self._crear_llm("MODEL_INVESTIGADOR", "z-ai/glm-5.3-flash"),
            "redactor": self._crear_llm("MODEL_RAG", "qwen/qwen3.7-flash"),
            "ligero": self._crear_llm("MODEL_LIGERO", "nvidia/nemotron-3.5-lightning:free"),
        }

        # Construir grafo
        self.grafo = self._construir_grafo()

    def _crear_llm(self, env_var: str, default: str) -> ChatOpenAI:
        """Crear instancia LLM configurada para OpenRouter."""
        api_key = os.getenv("OPENROUTER_API_KEY")
        base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        model = os.getenv(env_var, default)

        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=0.1,
            max_tokens=4000,
            timeout=60,
        )

    def _construir_grafo(self) -> StateGraph:
        """Construir grafo de estados LangGraph."""
        workflow = StateGraph(AgentState)

        # Nodos principales
        workflow.add_node("orquestador", self._nodo_orquestador)
        workflow.add_node("investigador", self._nodo_investigador)
        workflow.add_node("director_comercial", self._nodo_director_comercial)
        workflow.add_node("redactor", self._nodo_redactor)
        workflow.add_node("ejecutar_herramientas", self._nodo_ejecutar_herramientas)
        workflow.add_node("recuperar_contexto", self._nodo_recuperar_contexto)
        workflow.add_node("guardar_memoria", self._nodo_guardar_memoria)

        # Punto de entrada
        workflow.set_entry_point("recuperar_contexto")

        # Flujo principal
        workflow.add_edge("recuperar_contexto", "orquestador")

        # Orquestador decide siguiente paso
        workflow.add_conditional_edges(
            "orquestador",
            self._decidir_siguiente_paso,
            {
                "investigador": "investigador",
                "director_comercial": "director_comercial",
                "redactor": "redactor",
                "ejecutar_herramientas": "ejecutar_herramientas",
                "guardar_memoria": "guardar_memoria",
                "fin": END
            }
        )

        # Sub-agentes vuelven al orquestador
        workflow.add_edge("investigador", "orquestador")
        workflow.add_edge("director_comercial", "orquestador")
        workflow.add_edge("redactor", "orquestador")
        workflow.add_edge("ejecutar_herramientas", "orquestador")
        workflow.add_edge("guardar_memoria", END)

        return workflow.compile()

    def _decidir_siguiente_paso(self, state: AgentState) -> str:
        """Lógica de decisión del orquestador (Green/Yellow/Red)."""
        if state.tarea_completada:
            return "fin"

        if state.requiere_aprobacion_humano:
            return "guardar_memoria"

        # Si hay plan activo, ejecutar siguiente paso
        if state.plan_actual and state.paso_actual_idx < len(state.plan_actual):
            paso = state.plan_actual[state.paso_actual_idx]
            if paso.herramienta:
                return "ejecutar_herramientas"
            elif paso.agente == "investigador":
                return "investigador"
            elif paso.agente == "director_comercial":
                return "director_comercial"
            elif paso.agente == "redactor":
                return "redactor"

        # Si no hay plan, crear uno nuevo
        if not state.plan_actual:
            return "director_comercial"  # El director planifica

        return "guardar_memoria"

    # ============================================================
    # NODOS DEL GRAFO
    # ============================================================

    def _nodo_recuperar_contexto(self, state: AgentState) -> AgentState:
        """Recuperar contexto relevante de memoria larga (RAG)."""
        if not state.mensaje_usuario:
            return state

        # Embedding de la consulta
        query_emb = self.embeddings.codificar_uno(state.mensaje_usuario)

        # Buscar documentos de conocimiento
        docs = self.db.buscar_documentos_similares(
            query_embedding=query_emb,
            limite=5,
            umbral_distancia=0.5
        )
        state.contexto_recuperado = docs

        # Buscar hechos semánticos relevantes
        hechos = self.db.buscar_hechos_semanticos(
            query_embedding=query_emb,
            limite=5,
            umbral=0.4
        )
        state.hechos_relevantes = hechos

        # Cargar memoria de conversación reciente
        state.historial_mensajes = self.memoria_corta.obtener_historial(ultimos=10)

        return state

    def _nodo_orquestador(self, state: AgentState) -> AgentState:
        """Orquestador principal: analiza, decide y coordina."""
        state.agente_activo = "orquestador"

        # Construir prompt con contexto
        system_prompt = self._prompt_orquestador()
        mensajes = [SystemMessage(content=system_prompt)]
        mensajes.extend(state.historial_mensajes[-6:])  # últimos 6 mensajes
        mensajes.append(HumanMessage(content=state.mensaje_usuario))

        # Añadir contexto recuperado
        if state.contexto_recuperado:
            ctx = "\n\n[CONOCIMIENTO RECUPERADO]\n"
            for d in state.contexto_recuperado:
                ctx += f"- {d['titulo']} ({d['categoria']}): {d['contenido'][:300]}...\n"
            mensajes.append(SystemMessage(content=ctx))

        if state.hechos_relevantes:
            hechos_txt = "\n\n[HECHOS RELEVANTES]\n"
            for h in state.hechos_relevantes:
                hechos_txt += f"- {h['entidad_tipo']}:{h['entidad_nombre']} - {h['hecho']}\n"
            mensajes.append(SystemMessage(content=hechos_txt))

        # Invocar LLM
        respuesta = self.llms["orquestador"].invoke(mensajes)

        # Actualizar estado
        state.historial_mensajes.append(HumanMessage(content=state.mensaje_usuario))
        state.historial_mensajes.append(AIMessage(content=respuesta.content))
        state.mensaje_usuario = ""  # Consumido

        # El orquestador puede generar un plan estructurado
        # (simplificado: parsear respuesta para detectar intención)
        self._parsear_intencion_orquestador(respuesta.content, state)

        return state

    def _nodo_investigador(self, state: AgentState) -> AgentState:
        """Agente Investigador: investiga empresas, mercado, competencia."""
        state.agente_activo = "investigador"

        system_prompt = """Eres el Agente Investigador de CAVA Estudio.
Tu función: investigar empresas, mercados, competencia y tendencias antes de contactos o reuniones.

HERRAMIENTAS DISPONIBLES:
- consultar_lead: buscar info de empresa/lead en CRM
- buscar_casos: buscar casos de estudio similares en base de conocimiento
- validar_politica: consultar políticas internas

PROCEDIMIENTO:
1. Identifica qué necesitas investigar (empresa, industria, competidores, problemas)
2. Usa herramientas para obtener datos
3. Sintetiza hallazgos en formato estructurado
4. Guarda descubrimientos en memoria semántica

FORMATO SALIDA:
{
  "empresa": "nombre",
  "industria": "...",
  "productos": [...],
  "competidores": [...],
  "problemas_detectados": [...],
  "oportunidades": [...],
  "fuentes": [...],
  "recomendacion_contacto": "..."
}"""

        # Ejecutar investigación usando herramientas
        resultado = self._ejecutar_investigacion(state)

        state.resultados_tools["investigacion"] = resultado
        state.historial_mensajes.append(
            AIMessage(content=f"[INVESTIGADOR] Investigación completada: {json.dumps(resultado, ensure_ascii=False)}")
        )

        return state

    def _nodo_director_comercial(self, state: AgentState) -> AgentState:
        """Director Comercial: orquesta pipeline, prioriza, decide acciones (Green/Yellow/Red)."""
        state.agente_activo = "director_comercial"

        system_prompt = """Eres el Director Comercial de CAVA Estudio.
Tu función: gestionar pipeline de ventas, priorizar oportunidades, decidir próximos pasos.

AUTONOMÍA GRADUADA:
🟢 VERDE (Autónomo - ejecuta sin preguntar):
- Clasificar nuevo lead (etapa 'nuevo' → 'contactado')
- Enviar seguimiento automático estándar
- Actualizar CRM con info nueva
- Programar recordatorios

🟡 AMARILLO (Propone + Humano aprueba):
- Cambiar etapa de oportunidad (ej. 'contactado' → 'reunion')
- Enviar propuesta comercial
- Escalar oportunidad importante a gerencia
- Modificar valor estimado >20%

🔴 ROJO (Humano debe autorizar):
- Descuento en propuesta >10%
- Escalamiento cliente premium (cuentas clave)
- Cancelación de proyecto
- Cambio de scope mayor

FLUJO:
1. Revisa pipeline (oportunidades activas)
2. Prioriza por: score_calidad + valor_estimado + urgencia
3. Decide acción según etapa y autonomía
4. Si requiere aprobación → estado.requiere_aprobacion_humano = True

HERRAMIENTAS:
- actualizar_crm: modificar oportunidades, contactos, empresas
- notificar_cliente: enviar emails/WhatsApp
- generar_propuesta: crear propuesta desde plantilla"""

        # Obtener pipeline actual
        pipeline = self.db.obtener_pipeline()

        # Construir prompt con pipeline
        pipeline_txt = "\n[PIPELINE ACTUAL]\n"
        for opp in pipeline[:10]:
            pipeline_txt += f"- #{opp['oportunidad_id']} {opp['empresa_nombre']} | {opp['etapa']} | ${opp['valor_estimado']:,.0f} | {opp['prioridad']} | {opp['probabilidad']}%\n"

        mensajes = [
            SystemMessage(content=system_prompt + pipeline_txt),
            HumanMessage(content="Analiza el pipeline y decide próximos pasos para hoy.")
        ]

        respuesta = self.llms["orquestador"].invoke(mensajes)  # Usar modelo potente

        # Parsear decisiones (simplificado)
        self._parsear_decisiones_director(respuesta.content, state)

        state.historial_mensajes.append(
            AIMessage(content=f"[DIRECTOR COMERCIAL] Decisiones: {respuesta.content[:500]}")
        )

        return state

    def _nodo_redactor(self, state: AgentState) -> AgentState:
        """Redactor Comercial: genera propuestas, emails, documentos."""
        state.agente_activo = "redactor"

        system_prompt = """Eres el Redactor Comercial de CAVA Estudio.
Tu función: generar propuestas comerciales, emails de seguimiento, documentos para clientes.

REGLAS:
- Usa plantillas de BD (plantillas.id) como base
- Personaliza variables {{ }} con datos reales de CRM
- Tono: profesional, cercano, experto en branding/packaging
- Incluye siempre: valor claro, próximos pasos, CTA
- Longitud: propuestas 2-4 páginas, emails 150-300 palabras

HERRAMIENTAS:
- generar_propuesta: crear documento desde plantilla
- consultar_lead: obtener datos para personalizar"""

        # Verificar si hay tarea de redacción pendiente
        if "redaccion" in state.resultados_tools:
            tarea = state.resultados_tools["redaccion"]
            resultado = self._ejecutar_redaccion(tarea, state)
            state.resultados_tools["redaccion_resultado"] = resultado

        state.historial_mensajes.append(
            AIMessage(content=f"[REDCTOR] Redacción completada.")
        )

        return state

    def _nodo_ejecutar_herramientas(self, state: AgentState) -> AgentState:
        """Ejecutar herramienta solicitada en el plan actual."""
        if not state.plan_actual or state.paso_actual_idx >= len(state.plan_actual):
            return state

        paso = state.plan_actual[state.paso_actual_idx]
        herramienta = paso.herramienta
        args = paso.argumentos

        # Mapear herramienta a función
        tools_map = {
            "consultar_lead": consultar_lead,
            "actualizar_crm": actualizar_crm,
            "generar_propuesta": generar_propuesta,
            "validar_politica": validar_politica,
            "notificar_cliente": notificar_cliente,
            "buscar_casos": buscar_casos,
        }

        if herramienta in tools_map:
            try:
                resultado = tools_map[herramienta](self.db, **args)
                state.resultados_tools[herramienta] = resultado
                paso.resultado = resultado
                paso.completado = True
                state.paso_actual_idx += 1
            except Exception as e:
                state.error = f"Error en {herramienta}: {str(e)}"
                paso.error = str(e)

        return state

    def _nodo_guardar_memoria(self, state: AgentState) -> AgentState:
        """Guardar interacción en memoria episódica y actualizar memoria semántica."""
        # Registrar en memoria episódica
        self.db.registrar_memoria_episodica(
            agente=state.agente_activo,
            tarea=state.mensaje_usuario or "procesamiento_interno",
            entrada={"mensaje": state.mensaje_usuario, "lead_id": state.lead_id},
            salida={"resultado": state.resultados_tools, "completada": state.tarea_completada},
            herramientas_usadas=list(state.resultados_tools.keys()),
            tokens_entrada=0,  # TODO: calcular real
            tokens_salida=0,
            latencia_ms=0,  # TODO: calcular real
            modelo_usado=self.llms[state.agente_activo].model_name,
            exito=state.error is None,
            error_mensaje=state.error
        )

        # Actualizar memoria corta
        self.memoria_corta.agregar_mensajes(state.historial_mensajes)

        state.tarea_completada = True
        return state

    # ============================================================
    # HELPERS
    # ============================================================

    def _prompt_orquestador(self) -> str:
        return """Eres el Orquestador Principal de CAVA Estudio.
Coordinas: Investigador, Director Comercial, Redactor.

TU ROL:
1. Entender la solicitud del usuario (Patricio, director de CAVA)
2. Recuperar contexto relevante (RAG + memoria)
3. Decidir qué sub-agente activar o qué herramienta usar
4. Mantener coherencia conversacional

REGLAS:
- Siempre responde en español
- Sé conciso y orientado a acción
- Si no tienes info suficiente → activa Investigador
- Si es decisión de pipeline → activa Director Comercial
- Si es redacción → activa Redactor
- Registra decisiones importantes en memoria"""

    def _parsear_intencion_orquestador(self, respuesta: str, state: AgentState):
        """Parsear respuesta del orquestador para detectar intención (simplificado)."""
        resp_lower = respuesta.lower()
        if "investig" in resp_lower or "buscar" in resp_lower or "analiz" in resp_lower:
            state.plan_actual = [PlanStep(agente="investigador", descripcion="Investigar lead/empresa")]
        elif "propuesta" in resp_lower or "redact" in resp_lower or "email" in resp_lower:
            state.plan_actual = [PlanStep(agente="redactor", descripcion="Redactar documento")]
        elif "pipeline" in resp_lower or "oportunidad" in resp_lower or "etapa" in resp_lower:
            state.plan_actual = [PlanStep(agente="director_comercial", descripcion="Gestionar pipeline")]

    def _parsear_decisiones_director(self, respuesta: str, state: AgentState):
        """Parsear decisiones del director comercial (simplificado)."""
        # En implementación real, usar structured output / function calling
        # Por ahora, marcar que hay decisiones pendientes
        if "aprob" in respuesta.lower() or "autoriz" in respuesta.lower():
            state.requiere_aprobacion_humano = True

    def _ejecutar_investigacion(self, state: AgentState) -> Dict:
        """Ejecutar lógica de investigación (usar tools)."""
        # Placeholder - la implementación real usaría las tools
        return {"estado": "completado", "hallazgos": []}

    def _ejecutar_redaccion(self, tarea: Dict, state: AgentState) -> Dict:
        """Ejecutar lógica de redacción."""
        return {"estado": "completado", "documento": ""}

    # ============================================================
    # INTERFAZ PÚBLICA
    # ============================================================

    def procesar_mensaje(self, mensaje: str, lead_id: int = None, oportunidad_id: int = None) -> Dict:
        """Procesar mensaje del usuario y retornar respuesta."""
        estado_inicial = AgentState(
            mensaje_usuario=mensaje,
            lead_id=lead_id,
            oportunidad_id=oportunidad_id,
            latencia_inicio=datetime.now()
        )

        # Ejecutar grafo
        resultado = self.grafo.invoke(estado_inicial)

        # Extraer última respuesta del asistente
        ultima_respuesta = ""
        for msg in reversed(resultado.get("historial_mensajes", [])):
            if isinstance(msg, AIMessage) and not msg.content.startswith("["):
                ultima_respuesta = msg.content
                break

        return {
            "respuesta": ultima_respuesta or "Procesado internamente.",
            "estado": resultado,
            "agente_activo": resultado.get("agente_activo"),
            "requiere_aprobacion": resultado.get("requiere_aprobacion_humano", False),
            "tools_usadas": list(resultado.get("resultados_tools", {}).keys())
        }

    def obtener_estadisticas(self) -> Dict:
        """Obtener estadísticas de uso de agentes."""
        return {
            "investigador": self.db.obtener_estadisticas_agente("investigador"),
            "director_comercial": self.db.obtener_estadisticas_agente("director_comercial"),
            "redactor": self.db.obtener_estadisticas_agente("redactor"),
            "orquestador": self.db.obtener_estadisticas_agente("orquestador"),
        }