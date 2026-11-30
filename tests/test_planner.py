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
        assert len(plan.pasos) >= 3
        tipos = [p.tipo.value for p in plan.pasos]
        assert "decision_comercial" in tipos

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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])