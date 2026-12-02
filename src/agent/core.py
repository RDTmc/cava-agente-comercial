"""
Núcleo del Agente CAVA - Orquestación principal con LangGraph.
Define el grafo de estados y la lógica de transición entre agentes.
"""

from typing import Dict, Any, List, Optional, Literal
from dataclasses import dataclass, field
from datetime import datetime
import json
import time
import uuid
from datetime import datetime
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseChatModel
import os
from dotenv import load_dotenv

from config.settings import (
    CAVA_TEST_MODE,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    MODEL_ORQUESTADOR,
    MODEL_INVESTIGADOR,
    MODEL_DIRECTOR,
    MODEL_REDACTOR,
    MODEL_LIGERO,
    MODEL_FALLBACK,
    LLM_TIMEOUT,
    LLM_TIMEOUTS,
    LLM_MAX_RETRIES,
    LLM_BACKOFF_BASE,
    LLM_TEMPERATURE,
    LLM_MAX_TOKENS,
    LLM_MAX_TOKENS_POR_ROL,
    is_llm_real_enabled,
)

from src.rag.database import get_db, CAVADatabase
from src.rag.embeddings import get_embeddings
from src.agent.planner import Planner, PlanStep, TipoPaso, PrioridadPaso, DecisionAgente
from src.agent.security_filter import validar_entrada
from src.agent.memory.short_term import ShortTermMemory
from src.agent.memory.long_term import LongTermMemory
from src.agent.observability import (
    generar_trace_id, generar_span_id, generar_session_id, log_evento, ObservabilityCollector,
)
from src.tools import (
    consultar_lead, actualizar_crm, generar_propuesta,
    validar_politica, notificar_cliente, buscar_casos,
    exportar_csv, importar_csv, calcular_score_lead
)

load_dotenv()

# Herramientas que modifican el CRM o envían comunicaciones: no se ejecutan sin
# confirmación explícita del usuario (autonomía graduada 🟡/🔴).
TOOLS_SENSIBLES = {"actualizar_crm", "notificar_cliente", "importar_csv"}

# Circuit breaker: tope estricto de iteraciones por herramienta en un turno
# (evita bucles ReAct que agotan presupuesto/latencia).
MAX_ITERACIONES_TOOL = 3

# Temas claramente fuera del dominio comercial (branding/packaging B2B). Si el
# mensaje cae aquí y no hay acción de CRM, se responde con un rechazo amable en
# lugar de dejar que el LLM conteste con conocimiento paramétrico (alucinación).
TEMAS_FUERA_DOMINIO = [
    "capital de", "moneda de", "mundial", "campeonato", "fútbol", "futbol",
    "partido de", "gol de", "medicamento", "dolor de", "síntoma", "sintoma",
    "receta de", "cocinar", "clima", "pronóstico", "pronostico", "temperatura",
    "lloverá", "llovera", "precio de las acciones", "cotización de",
    "cotizacion de", "banco central", "tasa de interés", "tasa de interes",
    "bitcoin", "pasaje", "vuelo", "hotel", "turismo",
]


def _json_serializable(obj):
    """Convertir objeto a JSON serializable (maneja datetime, date, Decimal, etc.)."""
    from decimal import Decimal
    from datetime import date
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _json_serializable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_serializable(v) for v in obj]
    if hasattr(obj, '__dict__'):
        return _json_serializable(obj.__dict__)
    return obj


class MockLLM(BaseChatModel):
    """LLM mock para testing sin API key."""
    
    def __init__(self, role: str = "mock"):
        super().__init__()
        self._role = role
    
    @property
    def _llm_type(self) -> str:
        return "mock"
    
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        from langchain_core.outputs import ChatGeneration, ChatResult
        from langchain_core.messages import AIMessage
        
        # Respuesta simulada según el rol
        if self._role == "orquestador":
            content = "[MOCK ORQUESTADOR] Entendido. Analizando solicitud y decidiendo siguiente paso."
        elif self._role == "investigador":
            content = '[MOCK INVESTIGADOR] {"empresa": "Test", "industria": "Test", "productos": [], "competidores": [], "problemas_detectados": [], "oportunidades": [], "fuentes": [], "recomendacion_contacto": "Contactar decisor"}'
        elif self._role == "director_comercial":
            content = "[MOCK DIRECTOR] Revisando pipeline. Priorizando oportunidades. Acciones: seguimiento automático (Green), proponer reunion (Yellow)."
        elif self._role == "redactor":
            content = "[MOCK REDACTOR] Propuesta generada desde plantilla con variables personalizadas."
        else:
            content = f"[MOCK {self._role.upper()}] Respuesta simulada para testing."
        
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])
    
    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop, run_manager, **kwargs)
    
    @property
    def model_name(self) -> str:
        return f"mock-{self._role}"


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
    recuperacion_error: Optional[str] = None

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
    tokens_entrada_ultimo: int = 0
    tokens_salida_ultimo: int = 0
    latencia_ultimo_ms: int = 0
    # Acumulados del turno completo (puede haber varias llamadas LLM)
    tokens_entrada_turno: int = 0
    tokens_salida_turno: int = 0
    llamadas_llm_turno: int = 0
    tool_calls_turno: int = 0
    costo_turno_usd: float = 0.0
    ttft_ultimo_ms: int = 0
    ttft_turno_ms: Optional[int] = None
    handoff_humano: bool = False
    origen: str = "api"  # 'chat' | 'test' | 'api'

    # Observabilidad y trazabilidad (OpenTelemetry + OpenInference)
    session_id: str = ""
    trace_id: str = ""
    span_id_actual: str = ""
    parent_span_id: Optional[str] = None


class CAVAAgent:
    """
    Agente principal CAVA - Orquestador comercial con múltiples sub-agentes.
    Usa LangGraph para gestión de estado y planificación adaptativa.
    """

    def __init__(self, db: CAVADatabase = None, test_mode: bool = None):
        self.db = db or get_db()
        self.embeddings = get_embeddings()
        self.planner = Planner(self.db, self.embeddings)
        self.memoria_corta = ShortTermMemory()
        self.memoria_larga = LongTermMemory(self.db, self.embeddings)
        # Historial de conversación a nivel de agente (persiste entre turnos del chat)
        self._historial_conversacion: List = []
        # Collector de observabilidad por sesión (métricas acumuladas)
        self._obs_collector: Optional[ObservabilityCollector] = None
        # Métricas finas de la última llamada LLM y circuit breaker de tools
        self._ultimo_ttft_ms: int = 0
        self._ultimo_costo_usd: float = 0.0
        self._costo_turno_acum: float = 0.0
        self._ttft_turno_min = None
        self._tool_calls: Dict[str, int] = {}
        # Determinar test_mode: parametro > variable de entorno > False por defecto
        if test_mode is None:
            test_mode = CAVA_TEST_MODE
        self.test_mode = test_mode

        # Configurar LLMs por rol
        if test_mode or not is_llm_real_enabled():
            # Mock LLMs para testing sin API key (fallback si no hay API key real)
            self.llms = {
                "orquestador": MockLLM("orquestador"),
                "investigador": MockLLM("investigador"),
                "director_comercial": MockLLM("director_comercial"),
                "redactor": MockLLM("redactor"),
                "ligero": MockLLM("ligero"),
                "fallback": MockLLM("orquestador"),
            }
        else:
            # LLMs reales via OpenRouter
            self.llms = {
                "orquestador": self._crear_llm("orquestador"),
                "investigador": self._crear_llm("investigador"),
                "director_comercial": self._crear_llm("director_comercial"),
                "redactor": self._crear_llm("redactor"),
                "ligero": self._crear_llm("ligero"),
                "fallback": self._crear_llm("fallback"),
            }

        # Construir grafo
        self.grafo = self._construir_grafo()

    def _crear_llm(self, rol: str) -> ChatOpenAI:
        """Crear instancia LLM configurada para OpenRouter (timeout/tokens por rol)."""
        model_map = {
            "orquestador": MODEL_ORQUESTADOR,
            "investigador": MODEL_INVESTIGADOR,
            "director_comercial": MODEL_DIRECTOR,
            "redactor": MODEL_REDACTOR,
            "ligero": MODEL_LIGERO,
            "fallback": MODEL_FALLBACK,
        }
        model = model_map.get(rol, MODEL_LIGERO)
        timeout = LLM_TIMEOUTS.get(rol, LLM_TIMEOUT)
        max_tokens = LLM_MAX_TOKENS_POR_ROL.get(rol, LLM_MAX_TOKENS)

        return ChatOpenAI(
            model=model,
            api_key=OPENROUTER_API_KEY,
            base_url=OPENROUTER_BASE_URL,
            temperature=LLM_TEMPERATURE,
            max_tokens=max_tokens,
            timeout=timeout,
            max_retries=0,
        )

    @staticmethod
    def _contenido_vacio(respuesta) -> bool:
        """True si la respuesta no trae texto útil.

        Los modelos de razonamiento pueden consumir todo el presupuesto de
        tokens en el razonamiento y devolver `content` vacío. Eso NO es una
        respuesta válida: se trata como fallo para reintentar/fallback.
        """
        contenido = getattr(respuesta, "content", "") or ""
        return not str(contenido).strip()

    @staticmethod
    def _extraer_costo(respuesta) -> float:
        """Costo del turno en USD si el proveedor lo informa (OpenRouter)."""
        rm = getattr(respuesta, "response_metadata", None) or {}
        tu = rm.get("token_usage") or {}
        try:
            return float(tu.get("cost") or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _invocar_stream(self, llm, mensajes) -> tuple:
        """Invoca el LLM en streaming para medir TTFT (Time To First Token).

        Devuelve (respuesta_tipo_AIMessage, ttft_ms). Si el proveedor no soporta
        streaming, lanza excepción y el llamador cae a `invoke`.
        """
        import time as _time
        from langchain_core.messages import AIMessage

        partes: list = []
        ttft_ms = None
        usage = {}
        rmeta = {}
        t0 = _time.time()
        for chunk in llm.stream(mensajes):
            contenido = getattr(chunk, "content", "") or ""
            if contenido:
                if ttft_ms is None:
                    ttft_ms = int((_time.time() - t0) * 1000)
                partes.append(contenido)
            um = getattr(chunk, "usage_metadata", None)
            if um:
                usage = um
            rm = getattr(chunk, "response_metadata", None)
            if rm:
                rmeta = rm
        msg = AIMessage(content="".join(partes))
        if usage:
            msg.usage_metadata = usage
        if rmeta:
            msg.response_metadata = rmeta
        return msg, ttft_ms

    def _invocar_con_reintentos(self, llm: ChatOpenAI, mensajes: list, rol: str) -> tuple:
        """
        Invocar LLM con reintentos acotados, presupuesto de tiempo y fallback.

        - Cada rol tiene su timeout (config.settings.LLM_TIMEOUTS).
        - Una respuesta vacía cuenta como fallo (modelos de razonamiento).
        - Si el proveedor primario falla o excede el timeout, se intenta una vez
          con `self.llms["fallback"]` (modelo rápido) antes de MockLLM.
        Retorna (respuesta, tokens_entrada, tokens_salida, latencia_ms).
        """
        import time as _time

        inicio = _time.time()
        ultimo_error = None
        span_id = generar_span_id()
        parent_span_id = getattr(self, "_span_id_padre_actual", None)
        trace_id = getattr(self, "_trace_id_actual", "")
        timeout_rol = LLM_TIMEOUTS.get(rol, LLM_TIMEOUT)

        def _medir(resp) -> tuple:
            usage = getattr(resp, "usage_metadata", None) or {}
            return usage.get("input_tokens", 0), usage.get("output_tokens", 0)

        def _es_timeout(exc) -> bool:
            texto = f"{type(exc).__name__} {exc}".lower()
            return any(k in texto for k in ("timeout", "timed out", "deadline"))

        for intento in range(1, LLM_MAX_RETRIES + 1):
            try:
                ttft_ms = None
                try:
                    # Streaming para medir TTFT; si el proveedor no lo soporta,
                    # se cae a invoke (TTFT ≈ latencia).
                    respuesta, ttft_ms = self._invocar_stream(llm, mensajes)
                except Exception:
                    respuesta = llm.invoke(mensajes)
                if self._contenido_vacio(respuesta):
                    raise ValueError("respuesta vacía (tokens de razonamiento agotados)")
                latencia_ms = int((_time.time() - inicio) * 1000)
                tokens_entrada, tokens_salida = _medir(respuesta)
                costo = self._extraer_costo(respuesta)
                tps = (tokens_salida / (latencia_ms / 1000.0)) if latencia_ms > 0 else 0.0
                self._ultimo_ttft_ms = ttft_ms if ttft_ms is not None else latencia_ms
                self._ultimo_costo_usd = costo
                self._costo_turno_acum += costo
                if (self._ttft_turno_min is None
                        or self._ultimo_ttft_ms < self._ttft_turno_min):
                    self._ttft_turno_min = self._ultimo_ttft_ms

                log_evento(
                    trace_id=trace_id,
                    span_id=span_id,
                    parent_span_id=parent_span_id,
                    span_kind="LLM",
                    nombre=f"llm.{rol}",
                    duracion_ms=latencia_ms,
                    atributos={
                        "llm.model_name": getattr(llm, "model_name", getattr(llm, "model", "mock")),
                        "llm.token_count.prompt": tokens_entrada,
                        "llm.token_count.completion": tokens_salida,
                        "llm.token_count.total": tokens_entrada + tokens_salida,
                        "llm.ttft_ms": ttft_ms,
                        "llm.tokens_per_sec": round(tps, 2),
                        "llm.cost_usd": costo,
                        "llm.rol": rol,
                        "llm.intento": intento,
                    },
                    exito=True,
                )
                if self._obs_collector:
                    self._obs_collector.registrar_llm(tokens_entrada, tokens_salida, latencia_ms, True)

                return respuesta, tokens_entrada, tokens_salida, latencia_ms

            except Exception as exc:
                ultimo_error = exc
                # Si el error fue por timeout, no insistir con el mismo modelo:
                # saltar directo al fallback acotado.
                if _es_timeout(exc):
                    break
                if intento < LLM_MAX_RETRIES:
                    _time.sleep(LLM_BACKOFF_BASE * (2 ** (intento - 1)))

        # --- Fallback acotado a un modelo rápido ---
        llm_fallback = self.llms.get("fallback")
        if llm_fallback is not None and llm_fallback is not llm:
            try:
                respuesta = llm_fallback.invoke(mensajes)
                if not self._contenido_vacio(respuesta):
                    latencia_ms = int((_time.time() - inicio) * 1000)
                    tokens_entrada, tokens_salida = _medir(respuesta)
                    log_evento(
                        trace_id=trace_id,
                        span_id=span_id,
                        parent_span_id=parent_span_id,
                        span_kind="LLM",
                        nombre=f"llm.{rol}.fallback",
                        duracion_ms=latencia_ms,
                        atributos={
                            "llm.model_name": getattr(llm_fallback, "model_name", getattr(llm_fallback, "model", "mock")),
                            "llm.token_count.prompt": tokens_entrada,
                            "llm.token_count.completion": tokens_salida,
                            "llm.rol": rol,
                            "llm.fallback": True,
                            "llm.error_primario": f"{type(ultimo_error).__name__}: {ultimo_error}"[:200],
                        },
                        exito=True,
                    )
                    if self._obs_collector:
                        self._obs_collector.registrar_llm(tokens_entrada, tokens_salida, latencia_ms, True)
                    return respuesta, tokens_entrada, tokens_salida, latencia_ms
            except Exception as exc_fb:
                ultimo_error = exc_fb

        # Si falló todo, usar MockLLM como fallback final
        latencia_ms = int((_time.time() - inicio) * 1000)
        log_evento(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            span_kind="LLM",
            nombre=f"llm.{rol}",
            duracion_ms=latencia_ms,
            atributos={
                "llm.model_name": getattr(llm, "model_name", getattr(llm, "model", "mock")),
                "llm.rol": rol,
                "llm.intento": LLM_MAX_RETRIES,
                "llm.fallback_mock": True,
            },
            exito=False,
            error=str(ultimo_error),
        )
        if self._obs_collector:
            self._obs_collector.registrar_llm(0, 0, latencia_ms, False)
            self._obs_collector.errores += 1

        respuesta_mock = MockLLM(rol).invoke(mensajes)
        return respuesta_mock, 0, 0, latencia_ms

    def _construir_grafo(self) -> StateGraph:
        """Construir grafo simple: contexto -> planificar -> ejecutar_plan -> guardar."""
        workflow = StateGraph(AgentState)

        workflow.add_node("recuperar_contexto", self._nodo_recuperar_contexto)
        workflow.add_node("planificar", self._nodo_planificar)
        workflow.add_node("ejecutar_plan", self._nodo_ejecutar_plan_completo)
        workflow.add_node("guardar_memoria", self._nodo_guardar_memoria)

        workflow.set_entry_point("recuperar_contexto")
        workflow.add_edge("recuperar_contexto", "planificar")
        workflow.add_edge("planificar", "ejecutar_plan")
        workflow.add_edge("ejecutar_plan", "guardar_memoria")
        workflow.add_edge("guardar_memoria", END)

        return workflow.compile()

    def _nodo_planificar(self, state: AgentState) -> AgentState:
        """Nodo único: crear plan basado en mensaje + contexto."""
        state.agente_activo = "orquestador"

        # --- OBSERVABILIDAD: inicializar session_id, trace_id, span raíz por turno ---
        if not state.session_id:
            state.session_id = generar_session_id()
            if self._obs_collector is None:
                self._obs_collector = ObservabilityCollector(state.session_id)
        if not state.trace_id:
            state.trace_id = generar_trace_id()
            self._obs_collector.registrar_trace(state.trace_id)
        state.span_id_actual = state.span_id_actual or generar_span_id()
        state.parent_span_id = None
        # Guardar en attrs de instancia para que _invocar_con_reintentos los lea
        self._trace_id_actual = state.trace_id
        self._span_id_padre_actual = None

        # Span AGENT raíz del turno
        log_evento(
            trace_id=state.trace_id,
            span_id=state.span_id_actual,
            parent_span_id=None,
            span_kind="AGENT",
            nombre="agent.planificar",
            duracion_ms=0.0,
            atributos={
                "agent.name": "cava-orquestador",
                "session_id": state.session_id,
                "mensaje_usuario": state.mensaje_usuario[:200],
            },
            exito=True,
        )

        # PASO 0: Validar entrada del usuario con Security Filter (DEALER simple)
        # Bloquea mensajes con palabras peligrosas antes de que lleguen al LLM
        es_valido, razon_rechazo = validar_entrada(state.mensaje_usuario)
        if not es_valido:
            state.agente_activo = "orquestador"
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="orquestador",
                agente="orquestador",
                descripcion="Rechazo de mensaje peligroso",
                argumentos={"razon": razon_rechazo},
                prioridad=PrioridadPaso.CRITICA
            )]
            state.tarea_completada = True
            state.error = razon_rechazo
            state.historial_mensajes.append(
                AIMessage(content=f"[SEGURIDAD] Mensaje bloqueado: {razon_rechazo}")
            )
            return state
        
        # Guardrail de dominio: rechazo amable de temas fuera del negocio.
        if self._es_fuera_de_dominio(state.mensaje_usuario):
            state.agente_activo = "orquestador"
            state.resultados_tools["redaccion"] = {"texto": (
                "Esa consulta está fuera de mi ámbito. Soy el asistente comercial "
                "de CAVA (branding y packaging B2B) y no manejo información de ese "
                "tipo. Puedo ayudarte con leads, fichas de empresa, pipeline de "
                "oportunidades, propuestas o casos de estudio.")}
            state.plan_actual = []
            state.tarea_completada = True
            state.historial_mensajes.append(
                AIMessage(content="[DOMINIO] Consulta fuera del dominio comercial")
            )
            return state

        # Si ya hay plan (raro), no recrear
        if state.plan_actual:
            return state
        
        # Decidir agente usando reglas de negocio (reemplaza string matching frágil)
        decision = self.planner.decidir_agente_desde_estado({
            "mensaje_usuario": state.mensaje_usuario,
            "lead_id": state.lead_id,
            "oportunidad_id": state.oportunidad_id,
        })
        
        agente = decision.agente
        razon = decision.razon

        # Guardrail general: si el ruteo es genérico (orquestador) y no hay
        # contexto cercano, la consulta no tiene soporte -> rechazo amable.
        if agente == "orquestador" and self._es_consulta_sin_soporte(
                state.mensaje_usuario, state.contexto_recuperado):
            state.resultados_tools["redaccion"] = {"texto": (
                "No tengo esa información: está fuera del ámbito de CAVA "
                "(branding y packaging B2B) o no está en mi base de conocimiento. "
                "Puedo ayudarte con leads, fichas de empresa, pipeline, "
                "propuestas o casos de estudio.")}
            state.plan_actual = []
            state.tarea_completada = True
            state.historial_mensajes.append(
                AIMessage(content="[DOMINIO] Consulta sin soporte en la base")
            )
            return state
        
        # Construir plan según el agente decidido
        if agente == "actualizador":
            opp_id = self._extraer_id_oportunidad(state.mensaje_usuario)
            etapa = self._extraer_etapa(state.mensaje_usuario)
            cambios = {"etapa": etapa} if etapa else {}
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="actualizar_crm",
                agente="director_comercial",
                descripcion=("Actualizar la oportunidad"
                             + (f" #{opp_id}" if opp_id else "")
                             + (f" a la etapa «{etapa}»" if etapa else "")),
                argumentos={"accion": "actualizar_oportunidad",
                            "datos": {"oportunidad_id": opp_id, "cambios": cambios}},
                prioridad=PrioridadPaso.ALTA
            )]
        elif agente == "notificador":
            opp_id = self._extraer_id_oportunidad(state.mensaje_usuario)
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="notificar_cliente",
                agente="director_comercial",
                descripcion=(f"Notificar al cliente de la oportunidad #{opp_id}"
                             if opp_id else "Notificar al cliente"),
                argumentos=({"oportunidad_id": opp_id} if opp_id else {}),
                prioridad=PrioridadPaso.ALTA
            )]
        elif agente == "validador":
            tipo_validacion = "propuesta"
            for tv in ["descuento", "alcance", "terminos", "términos",
                       "contrato", "propuesta"]:
                if tv in (state.mensaje_usuario or "").lower():
                    tipo_validacion = "terminos" if tv == "términos" else tv
                    break
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="validar_politica",
                agente="director_comercial",
                descripcion=f"Validar política comercial: {tipo_validacion}",
                argumentos={"tipo_validacion": tipo_validacion, "datos": {}},
                prioridad=PrioridadPaso.ALTA
            )]
        elif agente == "investigador":
            msg_low = (state.mensaje_usuario or "").lower()
            if any(k in msg_low for k in ("score", "puntaje", "califica")):
                empresa_id = self._extraer_id_empresa(state.mensaje_usuario)
                if not empresa_id:
                    nombre = self._extraer_nombre_empresa(state.mensaje_usuario)
                    if nombre:
                        try:
                            lead = consultar_lead.func(self.db, nombre_empresa=nombre)
                            if isinstance(lead, dict):
                                empresa_id = ((lead.get("empresa") or {}).get("id")
                                              or lead.get("id"))
                        except Exception:
                            empresa_id = None
                if empresa_id:
                    state.plan_actual = [
                        PlanStep(
                            tipo=TipoPaso.HERRAMIENTA,
                            herramienta="consultar_lead",
                            agente="investigador",
                            descripcion=f"Consultar ficha (empresa {empresa_id})",
                            argumentos={"empresa_id": empresa_id},
                            prioridad=PrioridadPaso.ALTA
                        ),
                        PlanStep(
                            tipo=TipoPaso.HERRAMIENTA,
                            herramienta="calcular_score_lead",
                            agente="investigador",
                            descripcion=f"Calcular score del lead (empresa {empresa_id})",
                            argumentos={"empresa_id": empresa_id},
                            prioridad=PrioridadPaso.ALTA
                        ),
                    ]
                else:
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.INVESTIGACION,
                        agente="investigador",
                        descripcion=f"Investigar: {state.mensaje_usuario}",
                        argumentos={"consulta": state.mensaje_usuario},
                        prioridad=PrioridadPaso.ALTA
                    )]
            elif state.lead_id:
                state.plan_actual = self.planner.crear_plan_investigacion_lead(state.lead_id).pasos
            elif state.oportunidad_id:
                state.plan_actual = self.planner.crear_plan_investigacion_lead(state.oportunidad_id).pasos
            else:
                # Prioridad: un ID explícito ("empresa id 30") es más fiable que
                # el nombre extraído, que puede quedar como "la empresa id 30".
                empresa_id = self._extraer_id_empresa(state.mensaje_usuario)
                nombre_empresa = (None if empresa_id
                                  else self._extraer_nombre_empresa(state.mensaje_usuario))
                if empresa_id:
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.HERRAMIENTA,
                        herramienta="consultar_lead",
                        agente="investigador",
                        descripcion=f"Consultar ficha de la empresa id {empresa_id} en el CRM",
                        argumentos={"empresa_id": empresa_id},
                        prioridad=PrioridadPaso.ALTA
                    )]
                elif nombre_empresa:
                    # Hay empresa mencionada: consultar su ficha en el CRM por nombre
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.HERRAMIENTA,
                        herramienta="consultar_lead",
                        agente="investigador",
                        descripcion=f"Consultar ficha de {nombre_empresa} en el CRM",
                        argumentos={"nombre_empresa": nombre_empresa},
                        prioridad=PrioridadPaso.ALTA
                    )]
                else:
                    # Sin empresa específica, plan de investigación general
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.INVESTIGACION,
                        agente="investigador",
                        descripcion=f"Investigar: {state.mensaje_usuario}",
                        argumentos={"consulta": state.mensaje_usuario},
                        prioridad=PrioridadPaso.ALTA
                    )]
        elif agente == "redactor":
            opp_id = (state.oportunidad_id
                      or self._extraer_id_oportunidad(state.mensaje_usuario))
            if opp_id:
                state.plan_actual = self.planner.crear_plan_propuesta_comercial(opp_id).pasos
            else:
                state.plan_actual = [PlanStep(
                    tipo=TipoPaso.REDACCION,
                    agente="redactor",
                    descripcion=f"Redactar: {state.mensaje_usuario}",
                    argumentos={"consulta": state.mensaje_usuario},
                    prioridad=PrioridadPaso.ALTA
                )]
        elif agente == "director_comercial":
            state.plan_actual = self.planner.crear_plan_gestion_pipeline().pasos
        elif agente == "importador_csv":
            # Extraer solo la parte del CSV del mensaje (buscar la línea de encabezado)
            lineas = state.mensaje_usuario.split('\n')
            linea_csv_inicio = None
            encabezados_csv = ('id,', 'empresa_id,', 'nombre,', 'titulo,', 'contacto_id,', 'oportunidad_id,')
            for i, linea in enumerate(lineas):
                if linea.strip().lower().startswith(encabezados_csv):
                    linea_csv_inicio = i
                    break
            if linea_csv_inicio is not None:
                contenido_csv = '\n'.join(lineas[linea_csv_inicio:])
            else:
                contenido_csv = state.mensaje_usuario
            
            # Detectar entidad del mensaje (empresas, contactos, oportunidades, documentos)
            entidad = "empresas"  # default
            for ent in ["empresas", "contactos", "oportunidades", "documentos"]:
                if ent in state.mensaje_usuario.lower():
                    entidad = ent
                    break
            
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="importar_csv",
                agente="importador_csv",
                descripcion=f"Importar datos desde CSV al CRM ({entidad})",
                argumentos={"contenido_csv": contenido_csv, "entidad": entidad},
                prioridad=PrioridadPaso.ALTA
            )]
        elif agente == "exportador_csv":
            entidad = "empresas"
            for ent in ["empresas", "contactos", "oportunidades", "documentos"]:
                if ent in state.mensaje_usuario.lower():
                    entidad = ent
                    break
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="exportar_csv",
                agente="exportador_csv",
                descripcion=f"Exportar {entidad} a CSV",
                argumentos={"entidad": entidad},
                prioridad=PrioridadPaso.ALTA
            )]
        else:
            # Orquestador: saludo o consulta general → respuesta conversacional
            # (NO ejecutar el plan de gestión de pipeline del director)
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.REDACCION,
                agente="orquestador",
                descripcion=f"Responder consulta general: {state.mensaje_usuario}",
                argumentos={"consulta": state.mensaje_usuario},
                prioridad=PrioridadPaso.MEDIA
            )]

        state.paso_actual_idx = 0
        state.historial_mensajes.append(
            AIMessage(content=f"[PLANNER] Decisión: {agente} — {razon} (confianza: {decision.confianza})")
        )
        return state

    @staticmethod
    def _extraer_nombre_empresa(mensaje: str) -> Optional[str]:
        """Extraer el nombre de una empresa del mensaje del usuario.

        Patrones soportados: "ficha de X", "empresa X", "la empresa X".
        Devuelve None si no se detecta ninguna empresa.
        """
        import re
        patrones = [
            r'ficha de\s+(.+?)(?:\s+y\s+|\?|$|¿|$)',
            r'(?:el\s+)?estado de\s+(.+?)(?:\s+y\s+|\?|$|¿|$)',
            r'(?:la\s+)?situación de\s+(.+?)(?:\s+y\s+|\?|$|¿|$)',
            r'\b(?:email|correo)(?:\s+de\s+seguimiento)?\s+para\s+(.+?)(?:\s+y\s+|\?|$|¿|$)',
            r'\bpara\s+((?-i:[A-ZÁÉÍÓÚÑ])[\wÁÉÍÓÚÑáéíóúñ&.\- ]+?)'
            r'(?:\s+y\s+|\?|$|¿|$)',
            r'(?:la\s+)?empresa\s+((?-i:[A-ZÁÉÍÓÚÑ])[\wÁÉÍÓÚÑáéíóúñ&.\- ]+?)'
            r'(?:\s+y\s+|\?|$|¿|$)',
            r'\bscore\s+(?:de|del|para)\s+(.+?)(?:\s+y\s+|\?|$|¿|$)',
            r'\b(?:quien|quién)\s+es\s+el\s+(?:director|dire|contacto|gerente)\s+de\s+'
            r'(.+?)(?:\s+y\s+|\?|$|¿|$)',
        ]
        for patron in patrones:
            m = re.search(patron, mensaje, re.IGNORECASE)
            if m:
                nombre = m.group(1).strip().rstrip('.,;: ')
                bajo = nombre.lower()
                if not nombre or bajo.startswith(("la ", "el ", "los ", "las ",
                                                  "una ", "un ", "oportunidad")):
                    continue
                return nombre
        return None

    @staticmethod
    def _extraer_id_empresa(mensaje: str) -> Optional[int]:
        """Extraer el ID numérico de una empresa del mensaje.

        Patrones: "empresa id 30", "empresa 30", "ficha 30", "id 30".
        Devuelve None si no se detecta ningún ID.
        """
        import re
        patrones = [
            r'empresa\s+id\s+(\d+)',
            r'empresa\s+(\d+)\b',
            r'ficha\s+(\d+)\b',
            r'\bid\s+(\d+)\b',
        ]
        for patron in patrones:
            m = re.search(patron, mensaje, re.IGNORECASE)
            if m:
                try:
                    return int(m.group(1))
                except ValueError:
                    continue
        return None

    @staticmethod
    def _extraer_etapa(mensaje: str) -> Optional[str]:
        """Extraer la etapa de oportunidad mencionada en el texto."""
        low = (mensaje or "").lower()
        mapa = {
            "cerrado_ganado": ["ganada", "ganado", "cerrado ganado", "cerrar ganada"],
            "cerrado_perdido": ["perdida", "perdido", "cerrado perdido"],
            "negociacion": ["negociacion", "negociación"],
            "propuesta": ["propuesta"],
            "reunion": ["reunion", "reunión"],
            "contactado": ["contactado", "contactada"],
            "nuevo": ["nuevo", "nueva"],
        }
        for etapa, claves in mapa.items():
            if any(c in low for c in claves):
                return etapa
        return None

    @staticmethod
    def _es_fuera_de_dominio(mensaje: str) -> bool:
        """True si el mensaje trata un tema claramente ajeno al negocio."""
        low = (mensaje or "").lower()
        return any(t in low for t in TEMAS_FUERA_DOMINIO)

    @staticmethod
    def _es_consulta_sin_soporte(mensaje: str, contexto) -> bool:
        """Consulta interrogativa fuera del dominio y sin contexto recuperado.

        Generaliza el guardrail de dominio: si no se recuperó conocimiento y la
        pregunta no tiene intención de CAVA/CRM, se rechaza en vez de dejar que
        el LLM responda con conocimiento paramétrico (alucinación).
        """
        low = (mensaje or "").lower().strip()
        # Solo hay soporte real si algún documento está cerca (< 0.7 de distancia).
        fuerte = any((d.get("distancia") or 1.0) < 0.7 for d in (contexto or []))
        if fuerte:
            return False
        cortesias = ["hola", "buenas", "gracias", "quién eres", "quien eres",
                     "en qué puedes", "en que puedes", "estás operativo",
                     "estas operativo", "ayudas", "ayuda"]
        if any(c in low for c in cortesias):
            return False
        dominio = [
            "cava", "lead", "empresa", "oportunidad", "pipeline", "crm",
            "cliente", "propuesta", "email", "correo", "caso", "informe",
            "política", "politica", "sop", "packaging", "branding", "rebranding",
            "precio", "presupuesto", "score", "contacto", "etapa", "ficha",
            "ventas", "proyecto", "marca", "diseño", "diseno", "fee",
        ]
        if any(d in low for d in dominio):
            return False
        interrogativo = low.endswith("?") or any(
            q in low for q in ["cuál", "cual", "quién", "quien", "cuánto",
                               "cuanto", "cómo ", "como ", "qué ", "que ",
                               "dónde", "donde", "por qué", "por que"])
        return interrogativo

    @staticmethod
    def _extraer_id_oportunidad(mensaje: str) -> Optional[int]:
        """Extraer el ID de una oportunidad mencionada en el texto.

        Patrones: "oportunidad 14", "opp 14", "oportunidad #14", "propuesta 14".
        Evita capturar porcentajes ("descuento del 30%").
        """
        import re
        patrones = [
            r'oportunidad\s*(?:n[°º]\s*|#\s*|id\s*)?(\d+)',
            r'\bopp\s*#?\s*(\d+)',
            r'propuesta\s*(?:n[°º]\s*|#\s*|id\s*)?(\d+)',
        ]
        for patron in patrones:
            m = re.search(patron, mensaje, re.IGNORECASE)
            if m:
                try:
                    return int(m.group(1))
                except ValueError:
                    continue
        return None

    def _llamar_tool(self, tool, db, trace_id: str = "", parent_span_id: Optional[str] = None, **args):
        """Invocar una tool de forma uniforme con logging de span TOOL.

        Las tools con @tool son StructuredTool (la función real está en .func),
        mientras que las funciones planas se llaman directamente.
        """
        fn = tool.func if hasattr(tool, "func") else tool
        tool_name = getattr(tool, "name", fn.__name__ if hasattr(fn, "__name__") else str(fn))
        span_id = generar_span_id()
        inicio = time.time()
        exito = True
        error_msg = None
        error_type = None
        # Circuit breaker: tope de iteraciones por herramienta en el turno.
        self._tool_calls[tool_name] = self._tool_calls.get(tool_name, 0) + 1
        if self._tool_calls[tool_name] > MAX_ITERACIONES_TOOL:
            error_msg = (f"circuit breaker: '{tool_name}' superó "
                         f"{MAX_ITERACIONES_TOOL} iteraciones en el turno")
            exito = False
            log_evento(
                trace_id=trace_id, span_id=span_id, parent_span_id=parent_span_id,
                span_kind="TOOL", nombre=f"tool.{tool_name}", duracion_ms=0.0,
                atributos={"tool.name": tool_name, "tool.status": "circuit_breaker",
                           "error.type": "MaxIterationsExceeded",
                           "tool.iteraciones": self._tool_calls[tool_name]},
                exito=False, error=error_msg,
            )
            raise RuntimeError(error_msg)
        try:
            resultado = fn(db, **args)
            return resultado
        except Exception as exc:
            exito = False
            error_type = type(exc).__name__
            error_msg = str(exc)
            raise
        finally:
            duracion_ms = int((time.time() - inicio) * 1000)
            log_evento(
                trace_id=trace_id,
                span_id=span_id,
                parent_span_id=parent_span_id,
                span_kind="TOOL",
                nombre=f"tool.{tool_name}",
                duracion_ms=duracion_ms,
                atributos={
                    "tool.name": tool_name,
                    "tool.status": "success" if exito else "error",
                    "error.type": error_type,
                    "tool.argumentos": {k: str(v)[:200] for k, v in args.items()},
                },
                exito=exito,
                error=error_msg,
            )
            if self._obs_collector:
                self._obs_collector.registrar_tool(exito)
                if not exito:
                    self._obs_collector.errores += 1

    def _nodo_ejecutar_plan_completo(self, state: AgentState) -> AgentState:
        """Ejecutar todos los pasos del plan secuencialmente en un solo nodo."""
        if not state.plan_actual:
            state.tarea_completada = True
            return state
        
        tools_map = {
            "consultar_lead": consultar_lead,
            "actualizar_crm": actualizar_crm,
            "generar_propuesta": generar_propuesta,
            "validar_politica": validar_politica,
            "notificar_cliente": notificar_cliente,
            "buscar_casos": buscar_casos,
            "exportar_csv": exportar_csv,
            "importar_csv": importar_csv,
            "calcular_score_lead": calcular_score_lead,
        }
        
        for i, paso in enumerate(state.plan_actual):
            state.paso_actual_idx = i
            state.agente_activo = paso.agente or "orquestador"
            
            try:
                if paso.herramienta and paso.herramienta in tools_map:
                    # Guardrail: acciones sensibles requieren confirmación humana.
                    if (paso.herramienta in TOOLS_SENSIBLES
                            and not paso.argumentos.get("aprobado_humano")):
                        state.requiere_aprobacion_humano = True
                        state.resultados_tools[paso.herramienta] = {
                            "pendiente_aprobacion": True,
                            "herramienta": paso.herramienta,
                            "detalle": paso.descripcion or "",
                        }
                        paso.completado = True
                        continue
                    resultado = self._llamar_tool(tools_map[paso.herramienta], self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, **paso.argumentos)
                    state.resultados_tools[paso.herramienta] = resultado
                    paso.resultado = resultado
                    paso.completado = True
                elif paso.agente == "investigador":
                    # Ejecutar lógica investigador (usar tools internamente)
                    resultado = self._ejecutar_investigacion(state)
                    if (isinstance(resultado, dict)
                            and resultado.get("estado") == "sin_criterios_busqueda"
                            and (state.contexto_recuperado or state.hechos_relevantes)):
                        # Fallback: sin criterios de CRM, responder con el
                        # conocimiento recuperado (RAG) en vez de "no encontré".
                        red = self._ejecutar_redaccion(
                            {"consulta": state.mensaje_usuario}, state)
                        if isinstance(red, dict) and red.get("texto"):
                            state.resultados_tools["redaccion"] = red
                            paso.completado = True
                            continue
                    state.resultados_tools["investigacion"] = resultado
                    paso.completado = True
                elif paso.agente == "director_comercial":
                    resultado = self._ejecutar_director_comercial(state)
                    state.resultados_tools["director_comercial"] = resultado
                    paso.completado = True
                elif paso.agente == "redactor":
                    resultado = self._ejecutar_redaccion(paso.argumentos, state)
                    state.resultados_tools["redaccion"] = resultado
                    paso.completado = True
                elif paso.agente == "orquestador" and paso.tipo == TipoPaso.REDACCION:
                    # Respuesta conversacional del orquestador (consulta general)
                    resultado = self._ejecutar_redaccion(paso.argumentos, state)
                    state.resultados_tools["redaccion"] = resultado
                    paso.completado = True
                else:
                    paso.completado = True
            except Exception as e:
                state.error = f"Error en paso {i} ({paso.descripcion}): {str(e)}"
                paso.error = str(e)
                # Handoff graceful: un breaker o fallo repetido escala a humano.
                if "circuit breaker" in str(e).lower():
                    state.handoff_humano = True
                break
        
        state.tarea_completada = True
        return state

    def _ejecutar_db_con_span(self, state: AgentState, tool_name: str, fn, **kwargs):
        """Ejecutar una consulta directa a la BD emitiendo span TOOL.

        Las ramas de sector/región/etapa de `_ejecutar_investigacion` consultan
        la BD sin pasar por una tool de LangChain. Sin este helper no dejaban
        rastro TOOL en el trace, lo que rompía la trazabilidad de H02.
        """
        span_id = generar_span_id()
        inicio = time.time()
        exito = True
        error_msg = None
        try:
            return fn(**kwargs)
        except Exception as exc:
            exito = False
            error_msg = str(exc)
            raise
        finally:
            duracion_ms = int((time.time() - inicio) * 1000)
            log_evento(
                trace_id=state.trace_id,
                span_id=span_id,
                parent_span_id=state.span_id_actual,
                span_kind="TOOL",
                nombre=f"tool.{tool_name}",
                duracion_ms=duracion_ms,
                atributos={
                    "tool.name": tool_name,
                    "tool.argumentos": {k: str(v)[:200] for k, v in kwargs.items()},
                },
                exito=exito,
                error=error_msg,
            )
            if self._obs_collector:
                self._obs_collector.registrar_tool(exito)
                if not exito:
                    self._obs_collector.errores += 1

    def _ejecutar_investigacion(self, state: AgentState) -> Dict:
        """Lógica simplificada de investigación usando tools."""
        # Usar tools directamente
        lead_id = state.lead_id or state.oportunidad_id
        if lead_id:
            lead_info = self._llamar_tool(consultar_lead, self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, lead_id=lead_id)
            casos = self._llamar_tool(buscar_casos, self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, lead_id=lead_id, limite=3)
            return {"lead": lead_info, "casos_similares": casos}

        # Sin ID específico: extraer filtros del mensaje para búsqueda libre
        mensaje = state.mensaje_usuario or ""
        filtros = {}
        empresa_id = self._extraer_id_empresa(mensaje)
        if empresa_id:
            lead_info = self._llamar_tool(consultar_lead, self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, empresa_id=empresa_id)
            return {"lead": lead_info, "casos_similares": [], "empresa_id_buscado": empresa_id}

        nombre_empresa = self._extraer_nombre_empresa(mensaje)
        if nombre_empresa:
            lead_info = self._llamar_tool(consultar_lead, self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, nombre_empresa=nombre_empresa)
            return {"lead": lead_info, "casos_similares": [], "nombre_empresa_buscado": nombre_empresa}

        # Detectar sector/industria
        for keyword in ["alimentos", "tecnología", "tecnologia", "retail", "salud", "construcción", "construccion", "educación", "educacion", "finanzas", "inmobiliaria", "automotriz", "energía", "energia", "telecomunicaciones", "packaging", "bebidas", "lácteos", "lacteos", "agroindustria"]:
            if keyword in mensaje.lower():
                filtros["industria"] = keyword
                break

        # Detectar región
        for keyword in ["metropolitana", "valparaíso", "valparaiso", "biobío", "biobio", "araucanía", "araucania", "antofagasta", "coquimbo", "los lagos", "los rios", "los ríos", "magallanes", "atacama", "tarapacá", "tarapaca", "o higgins", "ohiggins", "maule", "ñuble", "nuble", "arica", "parinacota"]:
            if keyword in mensaje.lower():
                filtros["region"] = keyword.title()
                break

        if filtros:
            empresas = self._ejecutar_db_con_span(
                state, "buscar_empresas", self.db.buscar_empresas,
                filtros=filtros, limite=10,
            )
            return {"empresas": empresas, "filtros": filtros, "total": len(empresas)}

        # Detectar etapa de oportunidad
        etapa_keywords = ["nuevo", "contactado", "reunion", "reunión", "propuesta", "negociacion", "negociación", "cerrado_ganado", "cerrado_perdido"]
        etapa_detectada = None
        for ek in etapa_keywords:
            if ek in mensaje.lower():
                etapa_detectada = ek
                break
        if etapa_detectada:
            oportunidades = self._ejecutar_db_con_span(
                state, "obtener_pipeline", self.db.obtener_pipeline,
                etapa=etapa_detectada,
            )
            return {"oportunidades_etapa": oportunidades, "etapa": etapa_detectada, "total": len(oportunidades)}

        return {"estado": "sin_criterios_busqueda"}

    def _ejecutar_director_comercial(self, state: AgentState) -> Dict:
        """Lógica del director comercial: resumen, conteo y priorización.

        `obtener_pipeline()` devuelve todos los registros (incluye cerradas).
        Aquí se separan las activas para no reportar 12 cuando hay 8.
        """
        pipeline = self._ejecutar_db_con_span(
            state, "obtener_pipeline", self.db.obtener_pipeline
        )
        mensaje = (state.mensaje_usuario or "").lower()
        cerradas = {"cerrado_ganado", "cerrado_perdido"}
        activas = [o for o in pipeline if (o.get("etapa") or "") not in cerradas]

        def _valor(o) -> float:
            try:
                return float(o.get("valor_estimado") or 0)
            except (TypeError, ValueError):
                return 0.0

        por_etapa: Dict[str, int] = {}
        for o in activas:
            etapa = o.get("etapa") or "sin_etapa"
            por_etapa[etapa] = por_etapa.get(etapa, 0) + 1

        top = sorted(activas, key=_valor, reverse=True)[:5]
        prioriza = any(k in mensaje for k in
                       ("prioriza", "priorizar", "por valor", "ranking", "top "))
        cuenta = any(k in mensaje for k in
                     ("cuántas", "cuantas", "cuántos", "cuantos",
                      "cuántas oportunidades", "cuantas oportunidades"))

        return {
            "pipeline_revisado": len(activas),
            "total_activas": len(activas),
            "total_registros": len(pipeline),
            "valor_total": round(sum(_valor(o) for o in activas), 2),
            "por_etapa": por_etapa,
            "top_oportunidades": [
                {
                    "id": o.get("oportunidad_id"),
                    "nombre": o.get("oportunidad_nombre"),
                    "empresa": o.get("empresa_nombre"),
                    "etapa": o.get("etapa"),
                    "valor": round(_valor(o), 2),
                }
                for o in top
            ],
            "prioriza": prioriza,
            "cuenta": cuenta,
            "acciones_sugeridas": ["seguimiento", "propuesta"],
        }

    def _ejecutar_redaccion(self, tarea: Dict, state: AgentState) -> Dict:
        """Lógica de redacción: propuesta, email o plantilla.

        Para emails/plantillas usa el LLM del redactor (no el orquestador) y
        entrega siempre el artefacto: si faltan datos, usa marcadores [ ] en
        lugar de pedir contexto antes de redactar.
        """
        opp_id = tarea.get("oportunidad_id") or state.oportunidad_id
        if opp_id:
            resultado = self._llamar_tool(generar_propuesta, self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, oportunidad_id=opp_id)
            return resultado

        consulta = tarea.get("consulta") or state.mensaje_usuario or "Saludo del usuario"
        msg = consulta.lower()
        es_email = any(k in msg for k in ("email", "correo"))
        es_plantilla = "plantilla" in msg

        # Contexto de la empresa mencionada (si la hay) para personalizar
        contexto_crm = ""
        crm = {
            "empresa": "", "contacto": "", "cargo": "",
            "oportunidad": "", "etapa": "", "valor": "",
        }
        if es_email or es_plantilla:
            nombre = self._extraer_nombre_empresa(consulta)
            if nombre:
                try:
                    lead = self._llamar_tool(
                        consultar_lead, self.db,
                        trace_id=state.trace_id,
                        parent_span_id=state.span_id_actual,
                        nombre_empresa=nombre,
                    )
                    if isinstance(lead, dict) and not lead.get("error"):
                        crm["empresa"] = lead.get("nombre") or nombre
                        partes = [f"Empresa: {crm['empresa']}"]
                        if lead.get("industria"):
                            partes.append(f"Industria: {lead['industria']}")
                        contactos = lead.get("contactos") or []
                        if contactos:
                            c = contactos[0]
                            crm["contacto"] = c.get("nombre") or ""
                            crm["cargo"] = c.get("cargo") or ""
                        opps = [o for o in (lead.get("oportunidades") or [])
                                if o.get("etapa") not in ("cerrado_ganado", "cerrado_perdido")]
                        if opps:
                            opp = opps[0]
                            try:
                                valor = float(opp.get("valor_estimado") or 0)
                                valor_txt = (f"${valor / 1_000_000:.1f}M"
                                             if valor >= 1_000_000 else f"${valor:,.0f}")
                            except (TypeError, ValueError):
                                valor_txt = "N/A"
                            crm.update(
                                oportunidad=opp.get("nombre") or "",
                                etapa=opp.get("etapa") or "",
                                valor=valor_txt,
                            )
                            partes.append(
                                f"Oportunidad: {crm['oportunidad']} "
                                f"(etapa {crm['etapa']}, {valor_txt})"
                            )
                        contexto_crm = "\n".join(partes)
                except Exception:
                    contexto_crm = ""

        if es_plantilla:
            # Una plantilla es un documento estructural: generarla de forma
            # determinista garantiza que esté completa (sin truncamientos por
            # tokens de razonamiento) y con latencia de milisegundos.
            cabecera = "**Plantilla de propuesta comercial — CAVA**"
            if contexto_crm:
                primera = contexto_crm.splitlines()[0]
                cabecera += f"\n\n_{primera}_"
            return {
                "texto": "\n".join([
                    cabecera,
                    "",
                    "**1) Contexto / necesidad**",
                    "- Situación actual del cliente y necesidad detectada: [describir]",
                    "- Objetivo del cliente: [reducir costos / estandarizar compras / asegurar abastecimiento]",
                    "",
                    "**2) Alcance**",
                    "- Productos y servicios incluidos: [branding, packaging, estrategia de marca]",
                    "- Cantidades estimadas y frecuencia de reposición: [mensual / trimestral]",
                    "- Exclusiones: [indicar lo que no está incluido]",
                    "",
                    "**3) Cronograma**",
                    "- Fase 1 — Diagnóstico y acuerdo de catálogo: [plazo]",
                    "- Fase 2 — Primera entrega: [plazo]",
                    "- Fase 3 — Reposición y seguimiento: [periodicidad]",
                    "",
                    "**4) Inversión y condiciones**",
                    "- Inversión estimada: [$ monto o porcentaje de ahorro]",
                    "- Condiciones de pago: [contado / 30 días]",
                    "- Vigencia de la oferta: [15 días]",
                    "",
                    "**5) Próximos pasos**",
                    "- Validación de la propuesta con [contacto]",
                    "- Firma de conformidad y alta de cuenta corporativa",
                    "- Contacto CAVA: [nombre, email, teléfono]",
                ]),
            }
        elif es_email:
            # Email de seguimiento: documento estructurado que se arma con los
            # datos reales del CRM. Determinista => sin truncamientos, sin
            # llamada LLM innecesaria y latencia de milisegundos.
            empresa = crm["empresa"] or "[Nombre de la empresa]"
            saludo = (f"Estimado/a {crm['contacto']}"
                      if crm["contacto"] else f"Estimado/a equipo de {empresa}")
            if crm["oportunidad"]:
                referencia = (
                    f"la propuesta **{crm['oportunidad']}**"
                    + (f" (etapa {crm['etapa']}, {crm['valor']})" if crm["etapa"] else "")
                )
            else:
                referencia = "nuestra propuesta de branding y packaging"
            return {
                "texto": "\n".join([
                    f"**Asunto:** Seguimiento — {crm['oportunidad'] or 'Propuesta comercial CAVA'}",
                    "",
                    f"{saludo}:",
                    "",
                    f"Me pongo en contacto para retomar la conversación sobre {referencia}.",
                    "Quería saber si pudieron revisarla y si tienen alguna duda sobre el "
                    "alcance, los precios o los tiempos de entrega.",
                    "",
                    "Quedo a disposición para agendar una llamada breve esta semana y "
                    "ajustar la oferta a lo que necesiten.",
                    "",
                    "Saludos cordiales,",
                    "[Tu nombre]",
                    "CAVA — Estudio de Branding",
                ]),
            }
        else:
            system = (
                "Eres el Orquestador de CAVA, estudio de branding y packaging B2B. "
                "Responde de forma breve (máximo 3 frases), cordial y en español, "
                "considerando el historial de la conversación. NO te presentes de nuevo "
                "si ya lo hiciste en esta conversación. "
                "Si te saludan o preguntan si estás operativo, confirma que estás activo y "
                "ofrece acciones útiles (importar leads, consultar ficha de empresa, "
                "revisar pipeline, generar propuesta). "
                "NUNCA afirmes haber ejecutado acciones (enviar correos, actualizar el "
                "CRM, importar datos): esas acciones requieren confirmación explícita "
                "del usuario y las ejecuta el sistema, no tú."
            )
            llm = self.llms["orquestador"]
            rol = "orquestador"

        # Grounding: inyectar el conocimiento recuperado (RAG) para que las
        # respuestas factuales se sostengan en los documentos y no en la
        # memoria del modelo. Sin esto, FAQ/políticas/casos se alucinaban.
        if state.contexto_recuperado or state.hechos_relevantes:
            system += (
                "\n\nUsa EXCLUSIVAMENTE el CONOCIMIENTO RECUPERADO para los datos "
                "factuales (plazos, precios, políticas, resultados). Si la respuesta "
                "no está en el conocimiento, dilo con claridad y no la inventes. "
                "Cita la fuente con el formato [doc N] al afirmar un dato."
            )
            if state.contexto_recuperado:
                system += "\n\n[CONOCIMIENTO RECUPERADO]\n"
                for d in state.contexto_recuperado:
                    system += (
                        f"[doc {d.get('id')}] {d.get('titulo')} "
                        f"({d.get('categoria')}): {d.get('contenido')}\n"
                    )
            if state.hechos_relevantes:
                system += "\n[HECHOS RELEVANTES]\n"
                for h in state.hechos_relevantes:
                    system += (
                        f"- {h.get('entidad_tipo')}:{h.get('entidad_nombre')} - "
                        f"{h.get('hecho')}\n"
                    )

        mensajes = [SystemMessage(content=system)]
        mensajes.extend(self._historial_conversacion[-6:])
        mensajes.append(HumanMessage(content=consulta))
        try:
            respuesta, tokens_ent, tokens_sal, lat_ms = self._invocar_con_reintentos(
                llm, mensajes, rol
            )
            state.tokens_entrada_ultimo = tokens_ent
            state.tokens_salida_ultimo = tokens_sal
            state.latencia_ultimo_ms = lat_ms
            state.tokens_entrada_turno += tokens_ent
            state.tokens_salida_turno += tokens_sal
            state.llamadas_llm_turno += 1
            return {"texto": respuesta.content}
        except Exception as e:
            return {"error": f"No se pudo generar la redacción: {e}"}

    def _decidir_siguiente_paso(self, state: AgentState) -> str:
        """Lógica de decisión del orquestador (Green/Yellow/Red)."""
        # Si ya completada, terminar
        if state.tarea_completada:
            return "fin"

        # Si requiere aprobación humana, guardar y terminar
        if state.requiere_aprobacion_humano:
            return "guardar_memoria"

        # Si hay plan activo y quedan pasos, ejecutar siguiente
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

        # Si hay plan pero se completó todos los pasos
        if state.plan_actual and state.paso_actual_idx >= len(state.plan_actual):
            state.tarea_completada = True
            return "fin"

        # Si no hay plan, crear uno basado en la intención (solo primera vez)
        if not state.plan_actual and not state.get("plan_creado", False):
            state["plan_creado"] = True
            return "director_comercial"  # El director crea el plan

        # Por defecto, guardar memoria y terminar
        return "guardar_memoria"

    # ============================================================
    # NODOS DEL GRAFO
    # ============================================================

    def _nodo_recuperar_contexto(self, state: AgentState) -> AgentState:
        """Recuperar contexto relevante de memoria larga (RAG).

        Emite un span RETRIEVER con los IDs y distancias de los fragmentos
        recuperados (necesario para medir Context Precision/Recall y MRR).
        Un fallo de la base vectorial degrada a contexto vacío en lugar de
        tumbar el turno completo.
        """
        if not state.mensaje_usuario:
            return state

        span_id = generar_span_id()
        inicio = time.time()
        doc_ids: List[int] = []
        distancias: List[float] = []
        n_hechos = 0
        exito = True
        error = None
        try:
            # Embedding de la consulta
            query_emb = self.embeddings.codificar_uno(state.mensaje_usuario)

            # Buscar documentos de conocimiento
            docs = self.db.buscar_documentos_similares(
                query_embedding=query_emb,
                limite=8,
                umbral_distancia=0.65
            )
            # Fallback: si el umbral deja fuera casi todo (consultas difíciles),
            # reintentar más permisivo para no dejar la respuesta sin contexto.
            if len(docs) < 3:
                extra = self.db.buscar_documentos_similares(
                    query_embedding=query_emb,
                    limite=5,
                    umbral_distancia=0.9
                )
                vistos = {d.get("id") for d in docs}
                docs = docs + [d for d in extra if d.get("id") not in vistos]
            state.contexto_recuperado = docs
            doc_ids = [d.get("id") for d in docs]
            distancias = [round(float(d.get("distancia") or 0), 4) for d in docs]

            # Buscar hechos semánticos relevantes
            hechos = self.db.buscar_hechos_semanticos(
                query_embedding=query_emb,
                limite=5,
                umbral=0.4
            )
            state.hechos_relevantes = hechos
            n_hechos = len(hechos)
        except Exception as exc:
            exito = False
            error = str(exc)
            state.recuperacion_error = error
            state.contexto_recuperado = []
            state.hechos_relevantes = []
        finally:
            log_evento(
                trace_id=state.trace_id,
                span_id=span_id,
                parent_span_id=state.span_id_actual,
                span_kind="RETRIEVER",
                nombre="retriever.documentos",
                duracion_ms=(time.time() - inicio) * 1000,
                atributos={
                    "retrieval.query": (state.mensaje_usuario or "")[:200],
                    "retrieval.top_k": 8,
                    "retrieval.umbral_distancia": 0.65,
                    "db.system": "duckdb_vss",
                    "embeddings.model_name": getattr(self.embeddings, "modelo_nombre", None),
                    "retrieval.documents.count": len(doc_ids),
                    "retrieval.min_distance": (min(distancias) if distancias else None),
                    "retrieval.min_score": (round(1.0 - min(distancias), 4) if distancias else None),
                    "retrieval.doc_ids": doc_ids,
                    "retrieval.distancias": distancias,
                    "retrieval.n_hechos": n_hechos,
                },
                exito=exito,
                error=error,
            )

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

        # Invocar LLM con reintentos y medición de latencia/tokens
        respuesta, tokens_ent, tokens_sal, lat_ms = self._invocar_con_reintentos(
            self.llms["orquestador"], mensajes, "orquestador"
        )
        state.tokens_entrada_ultimo = tokens_ent
        state.tokens_salida_ultimo = tokens_sal
        state.latencia_ultimo_ms = lat_ms
        state.tokens_entrada_turno += tokens_ent
        state.tokens_salida_turno += tokens_sal
        state.llamadas_llm_turno += 1

        # Actualizar estado
        state.historial_mensajes.append(HumanMessage(content=state.mensaje_usuario))
        state.historial_mensajes.append(AIMessage(content=respuesta.content))
        state.mensaje_usuario = ""  # Consumido

        # Detectar intención y crear plan si no existe
        if not state.plan_actual:
            self._crear_plan_desde_intencion(respuesta.content, state)

        return state

    def _crear_plan_desde_intencion(self, respuesta: str, state: AgentState):
        """Crear plan usando el planner basado en reglas de negocio."""
        # Si ya hay plan, no recrear
        if state.plan_actual:
            return

        # Decidir agente usando reglas de negocio (reemplaza string matching frágil)
        decision = self.planner.decidir_agente_desde_estado({
            "mensaje_usuario": respuesta,
            "lead_id": state.lead_id,
            "oportunidad_id": state.oportunidad_id,
        })

        agente = decision.agente
        razon = decision.razon

        if agente == "investigador":
            if state.lead_id:
                state.plan_actual = self.planner.crear_plan_investigacion_lead(state.lead_id).pasos
            elif state.oportunidad_id:
                state.plan_actual = self.planner.crear_plan_investigacion_lead(state.oportunidad_id).pasos
            else:
                empresa_id = self._extraer_id_empresa(respuesta)
                nombre_empresa = (None if empresa_id
                                  else self._extraer_nombre_empresa(respuesta))
                if empresa_id:
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.HERRAMIENTA,
                        herramienta="consultar_lead",
                        agente="investigador",
                        descripcion=f"Consultar ficha de la empresa id {empresa_id} en el CRM",
                        argumentos={"empresa_id": empresa_id},
                        prioridad=PrioridadPaso.ALTA
                    )]
                elif nombre_empresa:
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.HERRAMIENTA,
                        herramienta="consultar_lead",
                        agente="investigador",
                        descripcion=f"Consultar ficha de {nombre_empresa} en el CRM",
                        argumentos={"nombre_empresa": nombre_empresa},
                        prioridad=PrioridadPaso.ALTA
                    )]
                else:
                    state.plan_actual = [PlanStep(
                        tipo=TipoPaso.INVESTIGACION,
                        agente="investigador",
                        descripcion=f"Investigar: {respuesta}",
                        argumentos={"consulta": respuesta},
                        prioridad=PrioridadPaso.ALTA
                    )]
        elif agente == "redactor":
            if state.oportunidad_id:
                state.plan_actual = self.planner.crear_plan_propuesta_comercial(state.oportunidad_id).pasos
            else:
                state.plan_actual = [PlanStep(
                    tipo=TipoPaso.REDACCION,
                    agente="redactor",
                    descripcion=f"Redactar: {respuesta}",
                    argumentos={"consulta": respuesta},
                    prioridad=PrioridadPaso.ALTA
                )]
        elif agente == "director_comercial":
            state.plan_actual = self.planner.crear_plan_gestion_pipeline().pasos
        else:
            # Orquestador: consulta general → respuesta conversacional
            state.plan_actual = [PlanStep(
                tipo=TipoPaso.REDACCION,
                agente="orquestador",
                descripcion=f"Responder consulta general: {respuesta}",
                argumentos={"consulta": respuesta},
                prioridad=PrioridadPaso.MEDIA
            )]

        state.paso_actual_idx = 0
        state.historial_mensajes.append(
            AIMessage(content=f"[PLANNER] Decisión: {agente} — {razon} (confianza: {decision.confianza})")
        )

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

        respuesta, tokens_ent, tokens_sal, lat_ms = self._invocar_con_reintentos(
            self.llms["orquestador"], mensajes, "director_comercial"
        )
        state.tokens_entrada_ultimo = tokens_ent
        state.tokens_salida_ultimo = tokens_sal
        state.latencia_ultimo_ms = lat_ms
        state.tokens_entrada_turno += tokens_ent
        state.tokens_salida_turno += tokens_sal
        state.llamadas_llm_turno += 1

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
            "exportar_csv": exportar_csv,
            "importar_csv": importar_csv,
            "calcular_score_lead": calcular_score_lead,
        }

        if herramienta in tools_map:
            try:
                resultado = self._llamar_tool(tools_map[herramienta], self.db, trace_id=state.trace_id, parent_span_id=state.span_id_actual, **args)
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
        # Serializar resultados para JSON (incluir trazabilidad)
        entrada_serializable = _json_serializable({
            "mensaje": state.mensaje_usuario,
            "lead_id": state.lead_id,
            "session_id": state.session_id,
            "trace_id": state.trace_id,
            "span_id": state.span_id_actual,
        })
        salida_serializable = _json_serializable({
            "resultado": state.resultados_tools,
            "completada": state.tarea_completada,
            "trace_id": state.trace_id,
            "span_id": state.span_id_actual,
        })

        # Duración total del turno para cerrar el span AGENT raíz
        duracion_turno_ms = 0.0
        if state.latencia_inicio:
            duracion_turno_ms = (datetime.now() - state.latencia_inicio).total_seconds() * 1000

        # Un bloqueo del filtro de seguridad NO es un fallo del agente: es el
        # comportamiento correcto. Se conserva la razón en error_mensaje y se
        # marca `security.blocked`, pero no infla la tasa de error.
        bloqueo_seguridad = bool(
            state.error and "política de seguridad" in str(state.error)
        )

        # Span AGENT raíz: cerrar con duración real del turno
        log_evento(
            trace_id=state.trace_id,
            span_id=state.span_id_actual,
            parent_span_id=None,
            span_kind="AGENT",
            nombre="agent.planificar",
            duracion_ms=duracion_turno_ms,
            atributos={
                "agent.name": "cava-orquestador",
                "session_id": state.session_id,
                "agente_activo": state.agente_activo,
                "tarea_completada": state.tarea_completada,
                "security.blocked": bloqueo_seguridad,
                "error": state.error,
            },
            exito=(state.error is None) or bloqueo_seguridad,
            error=state.error,
        )

        # Registrar en memoria episódica
        # Latencia del turno completo (no solo la última llamada LLM) y tokens
        # acumulados de todas las llamadas del turno.
        llm_agente = self.llms.get(state.agente_activo) or self.llms.get("orquestador")
        modelo_usado = getattr(llm_agente, "model_name", None) or getattr(llm_agente, "model", "mock")
        self.db.registrar_memoria_episodica(
            agente=state.agente_activo,
            tarea=state.mensaje_usuario or "procesamiento_interno",
            entrada=entrada_serializable,
            salida=salida_serializable,
            herramientas_usadas=list(state.resultados_tools.keys()),
            tokens_entrada=state.tokens_entrada_turno or state.tokens_entrada_ultimo,
            tokens_salida=state.tokens_salida_turno or state.tokens_salida_ultimo,
            latencia_ms=int(duracion_turno_ms or state.latencia_ultimo_ms),
            ttft_ms=self._ttft_turno_min,
            costo_usd=round(self._costo_turno_acum, 6),
            modelo_usado=modelo_usado,
            exito=(state.error is None) or bloqueo_seguridad,
            error_mensaje=state.error,
            origen=state.origen,
            trace_id=state.trace_id,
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

    # ============================================================
    # INTERFAZ PÚBLICA
    # ============================================================

    def _construir_respuesta_usuario(self, estado: Dict[str, Any], mensaje: str) -> str:
        """Construir respuesta legible para el usuario a partir del estado final (dict)."""
        agente = estado.get("agente_activo") or "orquestador"
        resultados = estado.get("resultados_tools") or {}
        error = estado.get("error")

        if error:
            if "bloqueado por política" in error or "bloqueado por politica" in error:
                return (
                    "🛡️ **No puedo procesar esa solicitud.**\n\n"
                    "El mensaje activó una política de seguridad del asistente. "
                    "Puedo ayudarte con consultas comerciales: fichas de empresas, "
                    "pipeline de oportunidades, propuestas y seguimientos.\n\n"
                    "¿Quieres reformular tu solicitud en ese contexto?"
                )
            if "circuit breaker" in error.lower():
                return (
                    "🟠 **Se detuvo la ejecución por seguridad** (posible bucle de "
                    "herramientas). El caso quedó marcado para **revisión humana**.\n\n"
                    "¿Quieres reformular la solicitud de otra manera?"
                )
            return f"⚠️ Ocurrió un error procesando tu solicitud: {error}"

        # Si hubo redacción conversacional (orquestador / consulta general)
        if "redaccion" in resultados:
            red = resultados["redaccion"]
            if isinstance(red, dict):
                texto = (red.get("texto") or red.get("contenido_markdown")
                         or red.get("contenido") or red.get("documento"))
                if texto:
                    return texto

        # Score ICP de un lead (antes que la ficha plana)
        if "calcular_score_lead" in resultados and isinstance(resultados["calcular_score_lead"], dict):
            sc = resultados["calcular_score_lead"]
            lead = resultados.get("consultar_lead") or {}
            nombre = None
            if isinstance(lead, dict):
                nombre = (lead.get("empresa") or {}).get("nombre") or lead.get("nombre")
            nombre = nombre or sc.get("empresa_nombre") or f"empresa {sc.get('empresa_id')}"
            return (f"📊 **Score del lead — {nombre}**: "
                    f"{sc.get('score_total', 'N/A')}/100 "
                    f"(nivel {sc.get('nivel', 'N/A')}).")

        # Si se consultó una ficha de empresa
        if "consultar_lead" in resultados:
            ficha = resultados["consultar_lead"]
            if isinstance(ficha, dict) and not ficha.get("error"):
                emp = ficha.get("empresa") or {}
                opps = ficha.get("oportunidades") or []
                # Nota: NO mostrar Score ICP ni info interna (solo para el agente)
                acciones_por_etapa = {
                    "nuevo": "Primer contacto: llamar o enviar email de presentación",
                    "contactado": "Agendar reunión de descubrimiento",
                    "reunion": "Enviar propuesta comercial",
                    "propuesta": "Seguimiento de la propuesta y objeciones",
                    "negociacion": "Definir condiciones finales y cerrar",
                }
                lineas = [f"🔍 **Ficha de {emp.get('nombre', 'la empresa')}**"]
                if emp.get("industria"):
                    lineas.append(f"- Industria: {emp['industria']} ({emp.get('tamaño', 'N/A')}, {emp.get('region', 'N/A')})")
                opp_activas = [o for o in opps if o.get("etapa") not in ("cerrado_ganado", "cerrado_perdido")]
                if opp_activas:
                    opp = opp_activas[0]
                    etapa = opp.get("etapa", "N/A")
                    lineas.append(f"- Etapa actual: **{etapa}**")
                    if opp.get("valor_estimado"):
                        valor = float(opp["valor_estimado"])
                        valor_str = f"${valor/1_000_000:.1f}M" if valor >= 1_000_000 else f"${valor:,.0f}"
                        lineas.append(f"- Valor estimado: {valor_str}")
                    accion = acciones_por_etapa.get(etapa)
                    if accion:
                        lineas.append(f"- Qué toca hacer: {accion}")
                else:
                    lineas.append("- Sin oportunidades activas. Qué toca hacer: prospección o primer contacto.")
                return "\n".join(lineas)
            elif isinstance(ficha, dict) and ficha.get("error"):
                return f"No pude encontrar la ficha: {ficha['error']}"

        # Si el director comercial revisó el pipeline
        if "director_comercial" in resultados:
            d = resultados["director_comercial"]
            if isinstance(d, dict):
                def _fmt_valor(v) -> str:
                    try:
                        v = float(v or 0)
                    except (TypeError, ValueError):
                        v = 0.0
                    if abs(v) >= 1_000_000:
                        return f"${v / 1_000_000:.1f}M"
                    return f"${v:,.0f}"

                total = d.get("total_activas", d.get("pipeline_revisado", 0))
                valor_total = d.get("valor_total", 0)
                por_etapa = d.get("por_etapa") or {}
                etapa_txt = ", ".join(f"{k}: {v}" for k, v in sorted(por_etapa.items()))
                top = d.get("top_oportunidades") or []

                if d.get("prioriza") and top:
                    lineas = ["🏆 **Oportunidades priorizadas por valor** (mayor a menor):"]
                    for i, o in enumerate(top, 1):
                        lineas.append(
                            f"{i}. **{o.get('nombre', 'N/A')}** — "
                            f"{o.get('empresa', 'N/A')} — "
                            f"{_fmt_valor(o.get('valor'))} ({o.get('etapa', 'N/A')})"
                        )
                    lineas.append(
                        f"\nTotal activas: {total} · valor total {_fmt_valor(valor_total)}."
                    )
                    return "\n".join(lineas)

                if d.get("cuenta"):
                    lineas = [
                        f"📊 **Hay {total} oportunidades activas** en el pipeline.",
                        f"- Valor total: {_fmt_valor(valor_total)}",
                    ]
                    if etapa_txt:
                        lineas.append(f"- Por etapa: {etapa_txt}")
                    return "\n".join(lineas)

                lineas = [
                    "📊 **Pipeline de oportunidades**",
                    f"- Oportunidades activas: {total}",
                    f"- Valor total: {_fmt_valor(valor_total)}",
                ]
                if etapa_txt:
                    lineas.append(f"- Por etapa: {etapa_txt}")
                if top:
                    lineas.append("- Mayores por valor:")
                    for o in top[:3]:
                        lineas.append(
                            f"  · {o.get('nombre', 'N/A')} — "
                            f"{o.get('empresa', 'N/A')} — {_fmt_valor(o.get('valor'))}"
                        )
                if estado.get("requiere_aprobacion_humano"):
                    lineas.append("\n⚠️ Algunas acciones requieren tu aprobación humana.")
                return "\n".join(lineas)

        # Si hubo investigación
        if "investigacion" in resultados:
            inv = resultados["investigacion"]
            if isinstance(inv, dict):
                # Saltar bloque de lead si hay búsqueda libre de empresas/etapas
                tiene_lead = inv.get("lead") is not None
                tiene_empresas = inv.get("empresas") is not None
                tiene_oportunidades_etapa = inv.get("oportunidades_etapa") is not None
                tiene_nombre_buscado = inv.get("nombre_empresa_buscado") is not None
                tiene_id_buscado = inv.get("empresa_id_buscado") is not None

                if tiene_lead and not (tiene_empresas or tiene_oportunidades_etapa or tiene_nombre_buscado or tiene_id_buscado):
                    if inv.get("estado") != "sin_lead_id":
                        lead = inv.get("lead", {})
                        casos = inv.get("casos_similares", [])
                        lineas = [f"🔍 **Investigador** ha completado la investigación."]
                        if lead and isinstance(lead, dict):
                            lineas.append(f"- Empresa: {lead.get('nombre', 'N/A')}")
                            lineas.append(f"- Industria: {lead.get('industria', 'N/A')}")
                            lineas.append(f"- Tamaño: {lead.get('tamaño', 'N/A')}")
                            lineas.append(f"- Región: {lead.get('region', 'N/A')}")
                        if casos:
                            lineas.append(f"- Casos similares encontrados: {len(casos)}")
                        return "\n".join(lineas)

                # Empresas encontradas por sector/región (búsqueda libre sin ID)
                if tiene_empresas:
                    filtros = inv.get("filtros", {})
                    filtro_txt = ", ".join(f"{k}: {v}" for k, v in filtros.items())
                    lineas = [f"🔍 **Empresas encontradas** ({filtro_txt}):"]
                    for emp in inv["empresas"][:10]:
                        nombre = emp.get("nombre", "N/A")
                        industria = emp.get("industria", "N/A")
                        region = emp.get("region", "N/A")
                        tamaño = emp.get("tamaño", "N/A")
                        lineas.append(f"- {nombre} ({industria}, {tamaño}, {region})")
                    lineas.append(f"\nTotal: {len(inv['empresas'])} empresa(s).")
                    return "\n".join(lineas)

                # Empresa buscada por nombre (sin ID específico)
                if tiene_nombre_buscado:
                    lead = inv.get("lead")
                    nombre_buscado = inv["nombre_empresa_buscado"]
                    lineas = [f"🔍 **Ficha de {nombre_buscado}**"]
                    if lead and isinstance(lead, dict):
                        if lead.get("industria"):
                            lineas.append(f"- Industria: {lead['industria']} ({lead.get('tamaño', 'N/A')}, {lead.get('region', 'N/A')})")
                        opps = lead.get("oportunidades") or []
                        opp_activas = [o for o in opps if o.get("etapa") not in ("cerrado_ganado", "cerrado_perdido")]
                        if opp_activas:
                            opp = opp_activas[0]
                            etapa = opp.get("etapa", "N/A")
                            lineas.append(f"- Etapa actual: **{etapa}**")
                            if opp.get("valor_estimado"):
                                try:
                                    valor = float(opp["valor_estimado"])
                                    valor_str = f"${valor/1_000_000:.1f}M" if valor >= 1_000_000 else f"${valor:,.0f}"
                                except (ValueError, TypeError):
                                    valor_str = "$0"
                                lineas.append(f"- Valor estimado: {valor_str}")
                        else:
                            lineas.append("- Sin oportunidades activas.")
                    else:
                        lineas.append("- No se encontraron detalles de la empresa.")
                    return "\n".join(lineas)

                # Empresa buscada por ID numérico
                if tiene_id_buscado:
                    lead = inv.get("lead")
                    empresa_id = inv["empresa_id_buscado"]
                    lineas = [f"🔍 **Ficha de empresa ID {empresa_id}**"]
                    if lead and isinstance(lead, dict):
                        nombre = lead.get("nombre", f"Empresa {empresa_id}")
                        lineas[0] = f"🔍 **Ficha de {nombre}**"
                        if lead.get("industria"):
                            lineas.append(f"- Industria: {lead['industria']} ({lead.get('tamaño', 'N/A')}, {lead.get('region', 'N/A')})")
                        opps = lead.get("oportunidades") or []
                        opp_activas = [o for o in opps if o.get("etapa") not in ("cerrado_ganado", "cerrado_perdido")]
                        if opp_activas:
                            opp = opp_activas[0]
                            etapa = opp.get("etapa", "N/A")
                            lineas.append(f"- Etapa actual: **{etapa}**")
                            if opp.get("valor_estimado"):
                                try:
                                    valor = float(opp["valor_estimado"])
                                    valor_str = f"${valor/1_000_000:.1f}M" if valor >= 1_000_000 else f"${valor:,.0f}"
                                except (ValueError, TypeError):
                                    valor_str = "$0"
                                lineas.append(f"- Valor estimado: {valor_str}")
                        else:
                            lineas.append("- Sin oportunidades activas.")
                    else:
                        lineas.append("- No se encontraron detalles de la empresa.")
                    return "\n".join(lineas)

                # Oportunidades por etapa
                if tiene_oportunidades_etapa:
                    etapa_txt = inv.get("etapa", "desconocida")
                    opps_lista = inv["oportunidades_etapa"]
                    lineas = [f"📋 **Oportunidades en etapa: {etapa_txt}**"]
                    for opp in opps_lista[:10]:
                        opp_id = opp.get("oportunidad_id", opp.get("id", "?"))
                        nombre = opp.get("oportunidad_nombre") or opp.get("nombre", "N/A")
                        empresa = opp.get("empresa_nombre", "N/A")
                        valor = opp.get("valor_estimado", 0) or 0
                        try:
                            valor = float(valor)
                            valor_str = f"${valor/1_000_000:.1f}M" if valor >= 1_000_000 else f"${valor:,.0f}"
                        except (ValueError, TypeError):
                            valor_str = "$0"
                        lineas.append(f"- #{opp_id} {nombre} — {empresa} — {valor_str}")
                    lineas.append(f"\nTotal: {len(opps_lista)} oportunidad(es).")
                    return "\n".join(lineas)

                # Estados sin resultado
                if inv.get("estado") in ("sin_lead_id", "sin_criterios_busqueda"):
                    return "No encontré información que coincida con tu búsqueda. ¿Podrías especificar el nombre de una empresa, un sector o una región?"

        # Si se generó una propuesta
        if "generar_propuesta" in resultados:
            prop = resultados["generar_propuesta"]
            if isinstance(prop, dict):
                return f"📄 **Redactor** ha generado la propuesta comercial.\n\n{prop.get('contenido', prop.get('documento', 'Propuesta generada.'))}"

        # Acciones sensibles pendientes de confirmación humana (no ejecutadas)
        pendientes = [k for k, v in resultados.items()
                      if isinstance(v, dict) and v.get("pendiente_aprobacion")]
        if pendientes:
            detalle = next((v.get("detalle") for v in resultados.values()
                            if isinstance(v, dict) and v.get("pendiente_aprobacion")
                            and v.get("detalle")), "")
            nombres = ", ".join(pendientes)
            encabezado = detalle or f"La acción «{nombres}»"
            return (
                f"🟡 **Confirmación requerida.** {encabezado}. Esta acción modifica "
                "datos del CRM y no se ejecuta sin tu aprobación.\n\n"
                "¿Confirmas que la realice? Responde «sí, confirma» para proceder."
            )

        # Resultado de validación de políticas
        if "validar_politica" in resultados and isinstance(resultados["validar_politica"], dict):
            v = resultados["validar_politica"]
            if not v.get("error"):
                estado_txt = "**VÁLIDA**" if v.get("valido") else "**NO válida**"
                lineas = [f"✅ Resultado de la validación de política: {estado_txt}."]
                for e in (v.get("errores") or [])[:5]:
                    lineas.append(f"- ⛔ {e}")
                for a in (v.get("advertencias") or [])[:5]:
                    lineas.append(f"- ⚠️ {a}")
                for r in (v.get("recomendaciones") or [])[:3]:
                    lineas.append(f"- 💡 {r}")
                return "\n".join(lineas)

        # Resultado de exportación a CSV
        if "exportar_csv" in resultados and isinstance(resultados["exportar_csv"], dict):
            e = resultados["exportar_csv"]
            if e.get("exito"):
                return (f"✅ **Exportación lista.** {e.get('filas_exportadas', 0)} "
                        f"fila(s) de «{e.get('entidad', 'datos')}» exportadas a CSV. "
                        "Puedo entregarte el contenido si lo necesitas.")

        # Si se usaron otras herramientas
        if resultados:
            tools = ", ".join(resultados.keys())
            return f"✅ Procesado correctamente. Tools ejecutadas: {tools}."

        # Respuesta por defecto según el agente activo
        respuestas_default = {
            "orquestador": "Entendido. He recibido tu solicitud y la estoy procesando. ¿En qué más puedo ayudarte con tu pipeline comercial?",
            "investigador": "Investigación completada. ¿Necesitas más detalles sobre algún lead o empresa específica?",
            "director_comercial": "Pipeline revisado. ¿Quieres que priorice alguna oportunidad en particular?",
            "redactor": "Documento generado. ¿Necesitas ajustes en la propuesta o el email?",
        }
        return respuestas_default.get(agente, "Procesado correctamente. ¿En qué más puedo ayudarte?")

    def procesar_mensaje(self, mensaje: str, lead_id: int = None, oportunidad_id: int = None,
                        origen: str = "api") -> Dict:
        """Procesar mensaje del usuario y retornar respuesta.

        `origen` etiqueta la ejecución para las métricas históricas:
        'chat' (usuario real), 'test' (suites) o 'api' (programático).
        """
        # Reiniciar attrs de observabilidad por turno (trace/span padre se renuevan)
        self._trace_id_actual = ""
        self._span_id_padre_actual = None
        self._tool_calls = {}
        self._costo_turno_acum = 0.0
        self._ttft_turno_min = None
        t0 = time.time()

        estado_inicial = AgentState(
            mensaje_usuario=mensaje,
            lead_id=lead_id,
            oportunidad_id=oportunidad_id,
            latencia_inicio=datetime.now(),
            origen=origen,
        )

        # Inicializar traza ANTES del grafo para que el span RETRIEVER (que
        # corre primero) comparta trace/raíz con el resto del turno.
        estado_inicial.session_id = estado_inicial.session_id or generar_session_id()
        if self._obs_collector is None:
            self._obs_collector = ObservabilityCollector(estado_inicial.session_id)
        if not estado_inicial.trace_id:
            estado_inicial.trace_id = generar_trace_id()
            self._obs_collector.registrar_trace(estado_inicial.trace_id)
        estado_inicial.span_id_actual = estado_inicial.span_id_actual or generar_span_id()

        # Ejecutar grafo con límite de recursión
        resultado = self.grafo.invoke(estado_inicial, config={"recursion_limit": 50})

        # Latencia extremo a extremo (no solo la última llamada LLM)
        latencia_total_ms = int((time.time() - t0) * 1000)
        try:
            resultado["latencia_total_ms"] = latencia_total_ms
        except Exception:
            pass

        # Construir respuesta visible para el usuario
        ultima_respuesta = self._construir_respuesta_usuario(resultado, mensaje)

        # Registrar el turno en el historial de conversación del agente
        self._historial_conversacion.append(HumanMessage(content=mensaje))
        self._historial_conversacion.append(AIMessage(content=ultima_respuesta))
        if len(self._historial_conversacion) > 12:
            self._historial_conversacion = self._historial_conversacion[-12:]

        return {
            "respuesta": ultima_respuesta,
            "estado": resultado,
            "agente_activo": resultado.get("agente_activo"),
            "requiere_aprobacion": resultado.get("requiere_aprobacion_humano", False),
            "tools_usadas": list(resultado.get("resultados_tools", {}).keys()),
            "latencia_total_ms": latencia_total_ms,
        }

    def obtener_estadisticas(self, dias: int = 7, incluir_test: bool = False,
                             incluir_legado: bool = True) -> Dict:
        """Obtener estadísticas históricas de uso por agente (desde DuckDB)."""
        return {
            "investigador": self.db.obtener_estadisticas_agente("investigador", dias, incluir_test, incluir_legado),
            "director_comercial": self.db.obtener_estadisticas_agente("director_comercial", dias, incluir_test, incluir_legado),
            "redactor": self.db.obtener_estadisticas_agente("redactor", dias, incluir_test, incluir_legado),
            "orquestador": self.db.obtener_estadisticas_agente("orquestador", dias, incluir_test, incluir_legado),
        }