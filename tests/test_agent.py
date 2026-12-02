"""
Tests de integración para el Agente CAVA (E2E).
"""

import pytest
from src.rag.database import init_db
from src.agent import CAVAAgent


@pytest.fixture(scope="module")
def agent():
    db = init_db("data/cava.duckdb")
    return CAVAAgent(db, test_mode=True)


class TestCAVAAgentE2E:
    """Tests end-to-end del agente completo."""

    def test_investigar_lead_existente(self, agent):
        """Test flujo completo: investigar lead."""
        result = agent.procesar_mensaje(
            "Investiga la empresa Agrícola Los Andes para primer contacto",
            lead_id=1,
            origen="test",
        )
        assert "respuesta" in result
        assert "agente_activo" in result
        assert "tools_usadas" in result
        assert "consultar_lead" in result["tools_usadas"]
        assert "buscar_casos" in result["tools_usadas"]

    def test_consultar_pipeline(self, agent):
        """Test consulta de pipeline."""
        result = agent.procesar_mensaje("¿Cómo va el pipeline hoy?", origen="test")
        assert "respuesta" in result
        assert result["agente_activo"] == "director_comercial"
        assert "director_comercial" in result["tools_usadas"]

    def test_ficha_empresa_por_id(self, agent):
        """Regresión #7: 'ficha de la empresa id 30' debe resolver por ID."""
        result = agent.procesar_mensaje("Consulta la ficha de la empresa id 30", origen="test")
        assert "respuesta" in result
        assert "consultar_lead" in result["tools_usadas"]
        assert "No se especificó" not in result["respuesta"]
        assert "Bruma" in result["respuesta"]

    def test_pipeline_cuenta_solo_activas(self, agent):
        """Regresión #11: no debe contar las oportunidades cerradas (12 → 8)."""
        result = agent.procesar_mensaje("Dime cuántas oportunidades activas hay", origen="test")
        respuesta = result["respuesta"]
        assert "8" in respuesta
        assert "12" not in respuesta
        assert "activas" in respuesta.lower()

    def test_pipeline_prioriza_por_valor(self, agent):
        """Regresión #12: ranking con nombres, montos y etapa."""
        result = agent.procesar_mensaje("Prioriza las oportunidades por valor", origen="test")
        respuesta = result["respuesta"]
        assert "Elqui" in respuesta
        assert "Empaques" in respuesta
        assert "$48.1M" in respuesta

    def test_extraer_empresa_para_email(self, agent):
        """Regresión: 'para Bruma Alimentos' resuelve empresa, no 'la oportunidad 14'."""
        assert CAVAAgent._extraer_nombre_empresa(
            "Redacta un email de seguimiento para Bruma Alimentos") == "Bruma Alimentos"
        assert CAVAAgent._extraer_nombre_empresa(
            "Genera una propuesta para la oportunidad 14") is None

    def test_email_seguimiento_determinista(self, agent):
        """El email se entrega completo con datos del CRM, sin pedir contexto."""
        result = agent.procesar_mensaje(
            "Redacta un email de seguimiento para Bruma Alimentos", origen="test")
        respuesta = result["respuesta"]
        assert "Bruma" in respuesta
        assert "Asunto" in respuesta
        assert "Estimad" in respuesta
        assert "contexto" not in respuesta.lower()

    def test_plantilla_completa(self, agent):
        """La plantilla incluye todas las secciones y no se trunca."""
        result = agent.procesar_mensaje(
            "Crea una plantilla de propuesta comercial", origen="test")
        respuesta = result["respuesta"]
        for seccion in ("Plantilla", "Alcance", "Cronograma", "Inversión", "Próximos pasos"):
            assert seccion in respuesta

    def test_generar_propuesta(self, agent):
        """Test generación de propuesta."""
        result = agent.procesar_mensaje("Genera propuesta para oportunidad 1", oportunidad_id=1, origen="test")
        assert "respuesta" in result
        assert "redaccion" in result["tools_usadas"] or "generar_propuesta" in result["tools_usadas"]

    def test_reactivar_leads_frios(self, agent):
        """Test reactivación de leads."""
        result = agent.procesar_mensaje("Reactiva leads fríos de más de 30 días", origen="test")
        assert "respuesta" in result

    def test_contexto_lead_especifico(self, agent):
        """Test que el agente usa el lead_id del contexto."""
        result = agent.procesar_mensaje("Dame info de este lead", lead_id=2, origen="test")
        assert "respuesta" in result

    def test_estadisticas_agentes(self, agent):
        """Test obtención de estadísticas."""
        stats = agent.obtener_estadisticas()
        assert "investigador" in stats
        assert "director_comercial" in stats
        assert "redactor" in stats
        for key, val in stats.items():
            assert "total_ejecuciones" in val
            assert "tasa_exito" in val


if __name__ == "__main__":
    pytest.main([__file__, "-v"])