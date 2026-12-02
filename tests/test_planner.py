"""
Tests unitarios para Planner.
"""

import pytest
from src.rag.database import init_db
from src.agent import Planner
from src.rag.embeddings import get_embeddings


@pytest.fixture(scope="module")
def planner():
    db = init_db("data/cava.duckdb")
    embeddings = get_embeddings()
    return Planner(db, embeddings)


class TestPlanner:
    """Tests para el planificador."""

    def test_crear_plan_investigacion_lead(self, planner):
        plan = planner.crear_plan_investigacion_lead(1)
        assert plan.objetivo is not None
        assert len(plan.pasos) >= 3
        # Verificar tipos de pasos
        tipos = [p.tipo.value for p in plan.pasos]
        assert "herramienta" in tipos
        assert "investigacion" in tipos
        assert "redaccion" in tipos

    def test_crear_plan_gestion_pipeline(self, planner):
        plan = planner.crear_plan_gestion_pipeline()
        assert plan.objetivo is not None
        assert len(plan.pasos) >= 2
        tipos = [p.tipo.value for p in plan.pasos]
        assert "decision_comercial" in tipos
        # El plan de gestión es read-only: no auto-incluye acciones sensibles.
        herramientas = {p.herramienta for p in plan.pasos if p.herramienta}
        assert not (herramientas & {"notificar_cliente", "actualizar_crm",
                                    "importar_csv"})

    def test_crear_plan_propuesta_comercial(self, planner):
        plan = planner.crear_plan_propuesta_comercial(1)
        assert plan.objetivo is not None
        assert len(plan.pasos) >= 4
        herramientas = [p.herramienta for p in plan.pasos if p.herramienta]
        assert "consultar_lead" in herramientas
        assert "buscar_casos" in herramientas
        assert "validar_politica" in herramientas
        # Nota: generar_propuesta se ejecuta internamente en paso tipo REDACCION
        tipos = [p.tipo.value for p in plan.pasos]
        assert "redaccion" in tipos

    def test_crear_plan_reactivacion(self, planner):
        plan = planner.crear_plan_reactivacion_leads_frios(30)
        assert plan.objetivo is not None
        assert len(plan.pasos) >= 3

    def test_plan_estado_inicial(self, planner):
        plan = planner.crear_plan_investigacion_lead(1)
        assert plan.estado == "pendiente"
        assert not plan.esta_completo()

    def test_plan_marcar_completado(self, planner):
        plan = planner.crear_plan_investigacion_lead(1)
        primer_paso_id = plan.pasos[0].id
        plan.marcar_completado(primer_paso_id, {"test": "ok"})
        assert plan.pasos[0].completado is True
        assert plan.pasos[0].resultado == {"test": "ok"}

    def test_obtener_siguiente_pendiente(self, planner):
        plan = planner.crear_plan_investigacion_lead(1)
        siguiente = plan.obtener_siguiente_pendiente()
        assert siguiente is not None
        assert siguiente.id == plan.pasos[0].id

    def test_serializar_plan(self, planner):
        plan = planner.crear_plan_investigacion_lead(1)
        json_str = planner.serializar_plan(plan)
        assert isinstance(json_str, str)
        assert "investigacion" in json_str.lower()


class TestDecidirAgente:
    """Tests para el planner basado en reglas de negocio (decidir_agente)."""

    def test_decidir_investigador_por_palabra_investigar(self, planner):
        d = planner.decidir_agente("investigar empresa TechFood")
        assert d.agente == "investigador"
        assert d.confianza >= 0.5
        assert "investigación" in d.razon.lower()

    def test_decidir_investigador_por_palabra_buscar(self, planner):
        d = planner.decidir_agente("buscar información de clientes")
        assert d.agente == "investigador"

    def test_decidir_investigador_por_palabra_analizar(self, planner):
        d = planner.decidir_agente("analizar mercado de lácteos")
        assert d.agente == "investigador"

    def test_decidir_investigador_por_palabra_empresa(self, planner):
        d = planner.decidir_agente("información de empresa Agrícola Los Andes")
        assert d.agente == "investigador"

    def test_decidir_investigador_por_palabra_competencia(self, planner):
        d = planner.decidir_agente("quiénes son la competencia")
        assert d.agente == "investigador"

    def test_decidir_redactor_por_palabra_propuesta(self, planner):
        d = planner.decidir_agente("generar propuesta para oportunidad 1")
        assert d.agente == "redactor"

    def test_decidir_redactor_por_palabra_email(self, planner):
        d = planner.decidir_agente("redactar email de seguimiento")
        assert d.agente == "redactor"

    def test_decidir_redactor_por_palabra_documento(self, planner):
        d = planner.decidir_agente("escribir documento comercial")
        assert d.agente == "redactor"

    def test_decidir_director_por_palabra_pipeline(self, planner):
        d = planner.decidir_agente("cómo va el pipeline hoy")
        assert d.agente == "director_comercial"

    def test_decidir_director_por_palabra_oportunidad(self, planner):
        d = planner.decidir_agente("revisar oportunidades activas")
        assert d.agente == "director_comercial"

    def test_decidir_director_por_palabra_etapa(self, planner):
        d = planner.decidir_agente("cambiar etapa de oportunidad a negociación")
        # Es una actualización sensible: se rutea a "actualizador" (que arma un
        # plan de director_comercial con guardrail de aprobación).
        assert d.agente in ("director_comercial", "actualizador")

    def test_score_conocimiento_no_es_calculo(self, planner):
        d = planner.decidir_agente("¿qué puntaje mínimo califica a un lead como SQL?")
        assert d.agente == "orquestador"

    def test_score_calculo_es_investigador(self, planner):
        d = planner.decidir_agente("calcula el score de la empresa id 2")
        assert d.agente == "investigador"

    def test_redaccion_prioridad_sobre_empresa(self, planner):
        d = planner.decidir_agente("necesito un email de seguimiento para la empresa austral")
        assert d.agente == "redactor"

    def test_actualizar_es_sensible(self, planner):
        d = planner.decidir_agente("actualiza el estado de la oportunidad 14 a ganada")
        assert d.agente == "actualizador"

    def test_notificar_es_sensible(self, planner):
        d = planner.decidir_agente("notifica al cliente de la oportunidad 14")
        assert d.agente == "notificador"

    def test_exportar_csv_no_importa(self, planner):
        assert planner.decidir_agente("exporta las empresas a un CSV").agente == "exportador_csv"
        assert planner.decidir_agente("importa este csv con id,nombre").agente == "importador_csv"

    def test_importacion_no_dispara_por_sustantivo(self, planner):
        # "importación" (sustantivo) no debe rutear a importador.
        assert planner.decidir_agente("¿cómo es el checklist de importación de datos?").agente != "importador_csv"

    def test_decidir_director_por_palabra_reactivar(self, planner):
        d = planner.decidir_agente("reactivar leads fríos")
        assert d.agente == "director_comercial"

    def test_decidir_director_por_palabra_inactivo(self, planner):
        d = planner.decidir_agente("oportunidades sin movimiento 30 días")
        assert d.agente == "director_comercial"

    def test_decidir_orquestador_default(self, planner):
        d = planner.decidir_agente("hola, ¿cómo estás?")
        assert d.agente == "orquestador"
        assert d.confianza < 0.7

    def test_decidir_orquestador_consulta_general(self, planner):
        d = planner.decidir_agente("cuál es el estado del sistema")
        assert d.agente == "orquestador"

    def test_decidir_agente_con_contexto_oportunidad(self, planner):
        """Si hay oportunidad_id y mensaje ambiguo → director_comercial."""
        d = planner.decidir_agente_desde_estado({
            "mensaje_usuario": "qué hacer hoy",
            "oportunidad_id": 1,
        })
        assert d.agente == "director_comercial"

    def test_decidir_agente_con_contexto_lead(self, planner):
        """Si hay lead_id y mensaje ambiguo → investigador."""
        d = planner.decidir_agente_desde_estado({
            "mensaje_usuario": "qué hacer hoy",
            "lead_id": 1,
        })
        assert d.agente == "investigador"

    def test_decidir_agente_prioridad_investigador_sobre_director(self, planner):
        """Si hay palabras de investigador y director, investigador gana (regla 1 antes que 3)."""
        d = planner.decidir_agente("investigar pipeline de oportunidades")
        assert d.agente == "investigador"

    def test_decidir_agente_prioridad_redactor_sobre_director(self, planner):
        """Si hay palabras de redactor y director, redactor gana (regla 2 antes que 3)."""
        d = planner.decidir_agente("redactar propuesta de oportunidad")
        assert d.agente == "redactor"

    def test_decision_agente_tiene_campos(self, planner):
        d = planner.decidir_agente("investigar empresa")
        assert hasattr(d, "agente")
        assert hasattr(d, "razon")
        assert hasattr(d, "confianza")
        assert 0.0 <= d.confianza <= 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])