"""
Planificador para CAVA Agente Comercial.
Genera planes de acción estructurados basados en el contexto y objetivos.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum
import json
import re


class TipoPaso(Enum):
    INVESTIGACION = "investigacion"
    DECISION_COMERCIAL = "decision_comercial"
    REDACCION = "redaccion"
    HERRAMIENTA = "herramienta"
    NOTIFICACION = "notificacion"
    ACTUALIZACION_CRM = "actualizacion_crm"


class PrioridadPaso(Enum):
    BAJA = 1
    MEDIA = 2
    ALTA = 3
    CRITICA = 4


@dataclass
class DecisionAgente:
    """Decisión de qué sub-agente activar, con justificación."""
    agente: str  # 'investigador', 'director_comercial', 'redactor', 'orquestador'
    razon: str
    confianza: float = 1.0  # 0.0 - 1.0


@dataclass
class PlanStep:
    """Paso individual en un plan de ejecución."""
    id: str = field(default_factory=lambda: f"step_{datetime.now().timestamp()}")
    tipo: TipoPaso = TipoPaso.HERRAMIENTA
    agente: str = ""  # 'investigador', 'director_comercial', 'redactor', 'orquestador'
    herramienta: str = ""  # nombre de la tool a ejecutar
    descripcion: str = ""
    argumentos: Dict[str, Any] = field(default_factory=dict)
    prioridad: PrioridadPaso = PrioridadPaso.MEDIA
    depende_de: List[str] = field(default_factory=list)  # IDs de pasos previos
    completado: bool = False
    resultado: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None


@dataclass
class Plan:
    """Plan completo de ejecución."""
    id: str = field(default_factory=lambda: f"plan_{datetime.now().timestamp()}")
    objetivo: str = ""
    pasos: List[PlanStep] = field(default_factory=list)
    creado_en: datetime = field(default_factory=datetime.now)
    actualizado_en: datetime = field(default_factory=datetime.now)
    estado: str = "pendiente"  # 'pendiente', 'en_progreso', 'completado', 'fallido'

    def agregar_paso(self, paso: PlanStep) -> "Plan":
        self.pasos.append(paso)
        self.actualizado_en = datetime.now()
        return self

    def obtener_siguiente_pendiente(self) -> Optional[PlanStep]:
        """Obtener siguiente paso pendiente cuyas dependencias estén cumplidas."""
        completados = {p.id for p in self.pasos if p.completado}
        for paso in self.pasos:
            if not paso.completado and all(dep in completados for dep in paso.depende_de):
                return paso
        return None

    def marcar_completado(self, paso_id: str, resultado: Any = None):
        for paso in self.pasos:
            if paso.id == paso_id:
                paso.completado = True
                paso.resultado = resultado
                paso.completed_at = datetime.now()
                break
        self.actualizado_en = datetime.now()

    def marcar_error(self, paso_id: str, error: str):
        for paso in self.pasos:
            if paso.id == paso_id:
                paso.error = error
                break
        self.actualizado_en = datetime.now()

    def esta_completo(self) -> bool:
        return all(p.completado for p in self.pasos)


class Planner:
    """
    Planificador adaptativo para el agente CAVA.
    Genera planes basados en tipo de tarea, contexto y pipeline actual.
    """

    def __init__(self, db, embeddings):
        self.db = db
        self.embeddings = embeddings

    def crear_plan_investigacion_lead(self, lead_id: int) -> Plan:
        """Plan para investigar un lead nuevo antes de contacto."""
        plan = Plan(objetivo=f"Investigar lead #{lead_id} para primer contacto")

        # Paso 1: Consultar lead en CRM
        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.HERRAMIENTA,
            herramienta="consultar_lead",
            agente="investigador",
            descripcion="Obtener datos básicos del lead desde CRM",
            argumentos={"lead_id": lead_id},
            prioridad=PrioridadPaso.ALTA
        ))

        # Paso 2: Buscar casos similares en base de conocimiento
        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.HERRAMIENTA,
            herramienta="buscar_casos",
            agente="investigador",
            descripcion="Buscar casos de estudio similares por industria/tamaño",
            argumentos={"lead_id": lead_id, "limite": 3},
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[0].id]
        ))

        # Paso 3: Investigar empresa (web, LinkedIn, etc. - simulado)
        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.INVESTIGACION,
            agente="investigador",
            descripcion="Investigar empresa: industria, competidores, problemas visibles",
            argumentos={"lead_id": lead_id},
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[0].id]
        ))

        # Paso 4: Generar preestudio estructurado
        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.REDACCION,
            agente="redactor",
            descripcion="Generar preestudio en formato estándar para director comercial",
            argumentos={"lead_id": lead_id, "formato": "preestudio"},
            prioridad=PrioridadPaso.MEDIA,
            depende_de=[plan.pasos[1].id, plan.pasos[2].id]
        ))

        return plan

    def crear_plan_gestion_pipeline(self) -> Plan:
        """Plan diario de gestión de pipeline para Director Comercial."""
        plan = Plan(objetivo="Gestión diaria de pipeline comercial")

        # Paso 1: Revisar pipeline completo
        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.DECISION_COMERCIAL,
            agente="director_comercial",
            descripcion="Revisar oportunidades activas, priorizar por score+valor+urgencia",
            prioridad=PrioridadPaso.CRITICA
        ))

        # Paso 2: Detectar oportunidades estancadas
        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.DECISION_COMERCIAL,
            agente="director_comercial",
            descripcion="Identificar oportunidades sin movimiento >14 días",
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[0].id]
        ))

        # Nota: el plan de gestión es READ-ONLY. Las acciones sensibles
        # (notificar_cliente, actualizar_crm) NO se incluyen aquí: se activan
        # solo si el usuario las pide explícitamente y pasan por confirmación.

        return plan

    def crear_plan_propuesta_comercial(self, oportunidad_id: int) -> Plan:
        """Plan para generar y enviar propuesta comercial."""
        plan = Plan(objetivo=f"Generar propuesta para oportunidad #{oportunidad_id}")

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.HERRAMIENTA,
            herramienta="consultar_lead",
            agente="redactor",
            descripcion="Obtener datos de empresa, contacto, oportunidad",
            argumentos={"oportunidad_id": oportunidad_id},
            prioridad=PrioridadPaso.CRITICA
        ))

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.HERRAMIENTA,
            herramienta="buscar_casos",
            agente="redactor",
            descripcion="Buscar casos de estudio relevantes para incluir",
            argumentos={"oportunidad_id": oportunidad_id, "limite": 2},
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[0].id]
        ))

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.HERRAMIENTA,
            herramienta="validar_politica",
            agente="redactor",
            descripcion="Validar propuesta contra políticas (descuentos, alcance, términos)",
            argumentos={"tipo_validacion": "propuesta",
                        "datos": {"oportunidad_id": oportunidad_id}},
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[0].id]
        ))

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.REDACCION,
            agente="redactor",
            descripcion="Generar propuesta desde plantilla con variables personalizadas",
            argumentos={"oportunidad_id": oportunidad_id, "plantilla": "propuesta_branding"},
            prioridad=PrioridadPaso.CRITICA,
            depende_de=[plan.pasos[0].id, plan.pasos[1].id]
        ))

        return plan

    def crear_plan_reactivacion_leads_frios(self, dias_sin_movimiento: int = 30) -> Plan:
        """Plan para reactivar leads/oportunidades frías."""
        plan = Plan(objetivo=f"Reactivar leads sin movimiento >{dias_sin_movimiento} días")

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.HERRAMIENTA,
            herramienta="consultar_lead",
            agente="investigador",
            descripcion="Buscar oportunidades estancadas en CRM",
            argumentos={"etapa": ["contactado", "reunion"], "dias_inactivo": dias_sin_movimiento},
            prioridad=PrioridadPaso.ALTA
        ))

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.INVESTIGACION,
            agente="investigador",
            descripcion="Investigar novedades en empresas estancadas (noticias, lanzamientos, cambios)",
            prioridad=PrioridadPaso.MEDIA,
            depende_de=[plan.pasos[0].id]
        ))

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.REDACCION,
            agente="redactor",
            descripcion="Redactar emails de reactivación personalizados con nuevo gancho",
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[1].id]
        ))

        plan.agregar_paso(PlanStep(
            tipo=TipoPaso.NOTIFICACION,
            agente="director_comercial",
            descripcion="Enviar reactivaciones (Green: automático) o proponer (Yellow)",
            prioridad=PrioridadPaso.ALTA,
            depende_de=[plan.pasos[2].id]
        ))

        return plan

    def adaptar_plan_segun_contexto(self, plan: Plan, contexto: Dict) -> Plan:
        """
        Adaptar plan existente según nuevo contexto (resultados previos, cambios en pipeline, etc.)
        """
        # Ejemplo: si investigación reveló que empresa es grande, añadir paso de validación legal
        if contexto.get("empresa_tamaño") == "grande":
            paso_extra = PlanStep(
                tipo=TipoPaso.HERRAMIENTA,
                herramienta="validar_politica",
                agente="director_comercial",
                descripcion="Validar términos enterprise (contrato marco, NDA, SLA)",
                prioridad=PrioridadPaso.ALTA
            )
            plan.agregar_paso(paso_extra)

        # Si hay competencia fuerte detectada, añadir análisis diferencial
        if contexto.get("competencia_fuerte"):
            paso_extra = PlanStep(
                tipo=TipoPaso.INVESTIGACION,
                agente="investigador",
                descripcion="Análisis competitivo detallado vs competidor principal",
                prioridad=PrioridadPaso.ALTA
            )
            plan.agregar_paso(paso_extra)

        return plan

    @staticmethod
    def _menciona_entidad_propia(mensaje: str) -> bool:
        """Detectar si el mensaje nombra una entidad (empresa/lead) con mayúscula.

        Se excluyen la primera palabra (mayúscula de inicio de oración) y los
        términos genéricos del sistema, para no confundir "¿Cómo estás?" ni
        "estado del sistema" con una consulta de ficha.
        """
        genericos = {
            "sistema", "plataforma", "aplicación", "aplicacion", "app",
            "servidor", "servicio", "servicios", "proyecto", "proceso",
            "agente", "bot", "modelo", "api", "base", "datos", "conexión",
            "conexion", "red", "estado", "situación", "situacion", "ficha",
            "empresa", "empresas", "lead", "leads", "cliente", "clientes",
            "oportunidad", "oportunidades", "pipeline", "crm", "hola", "dime",
            "dame", "muestra", "cuál", "cual", "qué", "que", "cómo", "como",
        }
        palabras = re.findall(r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}", mensaje)
        for i, palabra in enumerate(palabras):
            if i == 0:
                continue
            if palabra.lower() in genericos:
                continue
            return True
        return False

    def serializar_plan(self, plan: Plan) -> str:
        """Serializar plan a JSON para almacenamiento/logging."""
        return json.dumps({
            "id": plan.id,
            "objetivo": plan.objetivo,
            "estado": plan.estado,
            "creado_en": plan.creado_en.isoformat(),
            "pasos": [{
                "id": p.id, "tipo": p.tipo.value, "agente": p.agente,
                "herramienta": p.herramienta, "descripcion": p.descripcion,
                "argumentos": p.argumentos, "prioridad": p.prioridad.name,
                "depende_de": p.depende_de, "completado": p.completado,
                "error": p.error
            } for p in plan.pasos]
        }, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # DECISIÓN DE SUB-AGENTE BASADA EN REGLAS DE NEGOCIO
    # ------------------------------------------------------------------

    def decidir_agente(self, mensaje: str, contexto: Dict[str, Any] = None) -> DecisionAgente:
        """
        Decidir qué sub-agente activar basado en reglas de negocio.

        Las reglas se evalúan de arriba hacia abajo y se detienen en la primera
        que se cumple. Patrón adaptado de EXP 2 (TechStore planner).

        Reglas (orden de prioridad):
        1. Investigador: investigar, buscar, analizar, empresa, mercado, competencia, lead
        2. Redactor: propuesta, redactar, email, documento, escribir
        3. Director Comercial: pipeline, oportunidad, etapa, priorizar, gestionar, reactivar, frio, inactivo
        4. Orquestador (default): cualquier otra consulta

        Args:
            mensaje: Texto del usuario (se normaliza a minúsculas).
            contexto: Contexto adicional (oportunidad_id, lead_id, etc.)

        Returns:
            DecisionAgente con el agente, razón y confianza.
        """
        contexto = contexto or {}
        msg = re.sub(r'\s+', ' ', mensaje.lower().strip())

        # Normalizar jerga/abreviaturas frecuentes (word-boundary para no tocar
        # palabras completas como "propuesta").
        msg = re.sub(r"\bpropu\b", "propuesta", msg)
        msg = re.sub(r"\bopps\b", "oportunidades", msg)
        msg = re.sub(r"\bopp\b", "oportunidad", msg)
        msg = re.sub(r"\bpipe\b", "pipeline", msg)
        msg = re.sub(r"\bdire\b", "director", msg)
        msg = re.sub(r"\bmail\b", "email", msg)

        # Regla 0: Exportar CSV — no confundir "exporta ... csv" con importar.
        if ("csv" in msg and any(p in msg for p in
                ["exportar", "exporta", "descargar", "descarga", "generar csv"])):
            return DecisionAgente(
                agente="exportador_csv",
                razon="Mensaje requiere exportar datos a CSV",
                confianza=0.95
            )

        # Regla 0.1: Importar CSV — solo si el usuario quiere IMPORTAR/cargar datos.
        # Exigir verbo de acción con límite de palabra: "importación" (sustantivo)
        # no debe disparar una importación.
        quiere_importar = bool(re.search(
            r"\b(importar|importa|importe|subir|cargar|carga)\b", msg))
        menciona_origen = any(p in msg for p in
                              ["csv", "datos", "planilla", "excel", "archivo"])
        if quiere_importar and menciona_origen:
            return DecisionAgente(
                agente="importador_csv",
                razon="Mensaje requiere importar datos CSV al CRM",
                confianza=0.95
            )

        # Regla 0.15: Notificar al cliente (acción sensible, va gated)
        if re.search(r"\b(notifica|notificar|avisa|avisale|avísale)\b", msg):
            return DecisionAgente(
                agente="notificador",
                razon="Mensaje requiere notificar a un cliente (acción sensible)",
                confianza=0.85
            )

        # Regla 0.16: Actualizar/cambiar datos de CRM (acción sensible, va gated).
        # Debe ir antes que la regla de ficha/estado para no confundir
        # "actualiza el estado de X" con "en qué estado está X".
        if (re.search(r"\b(actualiza|actualizar|cambia|cambiar)\b", msg)
                and any(k in msg for k in ["oportunidad", "etapa", "estado",
                                           "lead", "empresa", "cliente"])):
            return DecisionAgente(
                agente="actualizador",
                razon="Mensaje requiere actualizar datos del CRM (acción sensible)",
                confianza=0.85
            )

        # Regla 0.2: Validación de políticas comerciales
        if (any(p in msg for p in ["valida", "validar", "validación", "validacion"])
                and any(p in msg for p in ["polic", "descuento", "términos",
                                           "terminos", "alcance", "contrato"])):
            return DecisionAgente(
                agente="validador",
                razon="Mensaje requiere validar una política comercial",
                confianza=0.85
            )

        # Regla 0.3: Calcular score/calificación de un lead (requiere verbo de
        # cálculo; "¿qué puntaje..." es una consulta de conocimiento, no un cálculo).
        if re.search(r"(calcula|calcular|calculame|calificame|punt[uú]a|"
                     r"score\s+(?:de|del|para))", msg):
            return DecisionAgente(
                agente="investigador",
                razon="Mensaje requiere calcular el score del lead (BANT)",
                confianza=0.85
            )

        # Regla 0.4: Persona de contacto de una empresa ("quién es el director de X")
        if re.search(r"(?:quien|quién)\s+es\s+(?:el|la)?\s*"
                     r"(?:director|dire|contacto|gerente|fundador)", msg):
            return DecisionAgente(
                agente="investigador",
                razon="Mensaje requiere identificar un contacto de la empresa",
                confianza=0.85
            )

        # Regla 0.5: Consulta de conocimiento (proceso/SOP/política/cronograma) sin
        # acción de redacción. Evita que "propuesta"/"seguimiento" secuestren la
        # ruta hacia redactor/director cuando en realidad se pregunta un dato.
        es_pregunta_proceso = any(p in msg for p in [
            "cronograma", "sop", "proceso", "política", "politica",
            "qué incluye", "que incluye", "debe incluir", "cómo funciona",
            "como funciona", "cuánto dura", "cuanto dura", "qué pasos",
            "que pasos", "qué dice la", "que dice la", "según el", "segun el",
            "qué caso", "que caso", "caso de estudio", "rango de",
            "qué diferenciador", "que diferenciador", "qué resultado",
            "que resultado", "qué ventaja", "que ventaja", "puntaje", "bant",
        ])
        accion_redaccion = any(p in msg for p in [
            "genera", "generar", "redacta", "redactar", "crea", "crear",
            "escribe", "escribir", "prepara", "preparar", "hazme", "borrador",
            "plantilla", "email", "correo",
        ])
        refiere_oportunidad = bool(re.search(r"oportunidad\s*\d+|\bopp\s*#?\s*\d+", msg))
        if es_pregunta_proceso and not accion_redaccion and not refiere_oportunidad:
            return DecisionAgente(
                agente="orquestador",
                razon="Consulta de conocimiento (proceso/SOP/política) sin acción de redacción",
                confianza=0.8
            )

        # Regla 0.5b: Ficha/estado de empresa — consultar estado de un lead/empresa específico
        # "Abre la ficha de X", "en qué etapa está X", "dime el estado de X", "cómo está X"
        # Se exige contexto de CRM para no confundir saludos ni consultas del sistema.
        palabras_ficha = ["ficha", "expediente"]
        pregunta_etapa = "etapa" in msg and ("esta" in msg or "está" in msg)
        saludo = any(p in msg for p in [
            "cómo estás", "como estas", "cómo está usted", "como esta usted",
            "qué tal", "que tal",
        ])
        consulta_generica_sistema = any(p in msg for p in [
            "estado del sistema", "estado de la plataforma", "estado de la app",
            "estado de la aplicación", "estado de la aplicacion",
            "estado del servidor", "estado de los servicios", "estado del servicio",
            "estado del agente", "estado del bot", "estado del modelo",
            "estado de la conexión", "estado de la conexion",
            "estado de la base de datos", "estado de la api",
            "situación del sistema", "situacion del sistema",
        ])
        contexto_crm = any(p in msg for p in [
            "empresa", "lead", "cliente", "cuenta", "oportunidad", "crm",
            "pipeline", "negocio", "prospecto", "ficha",
        ])
        consulta_estado_entidad = (
            any(p in msg for p in ["estado de", "situación de", "situacion de",
                                   "cómo está", "como esta"])
            and not consulta_generica_sistema
            and (contexto_crm or self._menciona_entidad_propia(mensaje))
        )
        if (any(p in msg for p in palabras_ficha)
                or pregunta_etapa
                or consulta_estado_entidad):
            return DecisionAgente(
                agente="investigador",
                razon="Mensaje requiere consultar la ficha/estado de una empresa en el CRM",
                confianza=0.85
            )

        # Regla 0.6: Empresas por sector o industria
        # "empresas del sector alimentos", "sector tecnología", "industria retail"
        palabras_sector = ["sector", "industria"]
        if any(p in msg for p in palabras_sector) and ("empresas" in msg or "empresa" in msg):
            return DecisionAgente(
                agente="investigador",
                razon="Mensaje requiere listar empresas por sector/industria",
                confianza=0.8
            )

        # Regla 0.7: Empresas por región
        # "empresas de la región metropolitana", "región metropolitana"
        if "región" in msg and ("empresas" in msg or "empresa" in msg):
            return DecisionAgente(
                agente="investigador",
                razon="Mensaje requiere listar empresas por región",
                confianza=0.8
            )

        # Regla 1: Director Comercial (alta prioridad) — reactivar, frío, inactivo
        # Estas palabras son más específicas que "lead" del investigador, así que
        # se evalúan primero para evitar falsos positivos.
        palabras_director_alta = [
            "reactiv", "frío", "frio", "inactivo",
        ]
        if any(p in msg for p in palabras_director_alta):
            return DecisionAgente(
                agente="director_comercial",
                razon="Mensaje requiere reactivación o gestión de leads/clientes inactivos",
                confianza=0.9
            )

        # Regla 2: Redactor — propuestas, emails, documentos. Tiene prioridad
        # sobre la investigación cuando el usuario pide explícitamente redactar.
        palabras_redactor = [
            "propuesta", "redact", "email", "documento", "escribir",
            "plantilla", "borrador", "presentación"
        ]
        if any(p in msg for p in palabras_redactor):
            return DecisionAgente(
                agente="redactor",
                razon="Mensaje requiere redacción de propuesta/documento/email",
                confianza=0.85
            )

        # Regla 3: Investigador — investigación de empresas, leads, mercado
        palabras_investigador = [
            "investig", "buscar", "analiz", "empresa", "mercado", "competencia",
            "lead", "cliente potencial", "prospecto", "industria", "sector"
        ]
        if any(p in msg for p in palabras_investigador):
            return DecisionAgente(
                agente="investigador",
                razon="Mensaje requiere investigación de empresa/lead/mercado",
                confianza=0.85
            )

        # Regla 4: Director Comercial — pipeline, oportunidades, etapas, gestión
        palabras_director = [
            "pipeline", "oportunidad", "etapa", "prioriz", "gestion",
            "seguimiento", "cerrar", "negociación", "valor", "probabilidad"
        ]
        if any(p in msg for p in palabras_director):
            return DecisionAgente(
                agente="director_comercial",
                razon="Mensaje requiere gestión de pipeline u oportunidad",
                confianza=0.85
            )

        # Regla 5 (default): Orquestador — consulta general o ambigua
        return DecisionAgente(
            agente="orquestador",
            razon="Consulta general sin intención específica detectada",
            confianza=0.5
        )

    def decidir_agente_desde_estado(self, estado: Dict[str, Any]) -> DecisionAgente:
        """
        Decidir agente basado en el estado del grafo (útil cuando ya hay contexto
        de lead_id u oportunidad_id).

        Si hay oportunidad_id activa y el mensaje no es claro, prefiere director_comercial.
        Si hay lead_id y el mensaje no es claro, prefiere investigador.
        """
        mensaje = estado.get("mensaje_usuario", "")
        lead_id = estado.get("lead_id")
        oportunidad_id = estado.get("oportunidad_id")

        decision = self.decidir_agente(mensaje, estado)

        # Si el mensaje es ambiguo (orquestador por defecto) pero hay contexto,
        # ajustar según el contexto disponible
        if decision.agente == "orquestador" and decision.confianza < 0.6:
            if oportunidad_id:
                decision.agente = "director_comercial"
                decision.razon = "Contexto de oportunidad activa → director comercial"
                decision.confianza = 0.6
            elif lead_id:
                decision.agente = "investigador"
                decision.razon = "Contexto de lead activo → investigador"
                decision.confianza = 0.6

        return decision