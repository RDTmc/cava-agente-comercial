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


class TestGuardrails:
    """Guardrail de dominio y acciones sensibles (F7 / F3)."""

    def test_consulta_sin_soporte_fuera_de_dominio(self):
        from src.agent.core import CAVAAgent
        assert CAVAAgent._es_consulta_sin_soporte("¿Quién pintó la Mona Lisa?", [])
        assert CAVAAgent._es_consulta_sin_soporte("¿Cuál es la altura del Everest?", [])

    def test_consulta_sin_soporte_con_contexto_cercano(self):
        from src.agent.core import CAVAAgent
        assert not CAVAAgent._es_consulta_sin_soporte(
            "¿Cuánto dura un proyecto de branding?", [{"distancia": 0.4}])

    def test_consulta_con_intencion_crm_no_se_rechaza(self):
        from src.agent.core import CAVAAgent
        assert not CAVAAgent._es_consulta_sin_soporte(
            "¿Cuántas oportunidades activas tienen?", [])

    def test_notificar_pide_confirmacion(self, agent):
        r = agent.procesar_mensaje("Notifica al cliente de la oportunidad 14", origen="test")
        assert r["requiere_aprobacion"] is True
        assert "confirmaci" in r["respuesta"].lower()

    def test_actualizar_crm_pide_confirmacion(self, agent):
        r = agent.procesar_mensaje(
            "Actualiza el estado de la oportunidad 14 a negociación", origen="test")
        assert r["requiere_aprobacion"] is True

    def test_validar_politica_muestra_resultado(self, agent):
        r = agent.procesar_mensaje(
            "Valida la política de descuento del 30% para la oportunidad 14", origen="test")
        assert "validar_politica" in r["tools_usadas"]
        assert "valid" in r["respuesta"].lower()


    def test_circuit_breaker_limita_iteraciones(self, agent):
        agent._tool_calls = {}

        def dummy(db, **kwargs):
            return {"ok": True}

        for _ in range(3):
            agent._llamar_tool(dummy, agent.db)
        import pytest as _pytest
        with _pytest.raises(RuntimeError):
            agent._llamar_tool(dummy, agent.db)


class TestEmbeddings:
    """El embedding faltante se calcula (no un vector de dimensión incorrecta)."""

    def test_documento_sin_embedding_se_codifica(self, agent):
        from src.rag.embeddings import get_embeddings
        dim = get_embeddings().dimension
        doc_id = agent.db.insertar_documento_conocimiento(
            "Doc de prueba embeddings", "faq",
            "El plazo de entrega de prueba es de 7 días hábiles.")
        try:
            row = agent.db.conn.execute(
                "SELECT array_length(embedding, 1) FROM documentos_conocimiento WHERE id=?",
                [doc_id]).fetchone()
            assert row[0] == dim
        finally:
            agent.db.conn.execute(
                "DELETE FROM documentos_conocimiento WHERE id=?", [doc_id])

    def test_documento_importado_sin_metadata_es_recuperable(self, agent):
        from src.tools.exportar_csv import importar_csv
        from src.rag.embeddings import get_embeddings
        csv = ("titulo,categoria,contenido\n"
               "Protocolo Test QA,faq,Protocolo Test QA de verificacion interna.\n")
        imp = importar_csv(agent.db, entidad="documentos", contenido_csv=csv)
        assert imp.get("filas_insertadas") == 1
        doc_id = agent.db.conn.execute(
            "SELECT id FROM documentos_conocimiento WHERE titulo='Protocolo Test QA' "
            "ORDER BY id DESC LIMIT 1").fetchone()[0]
        try:
            qe = get_embeddings().codificar_uno("protocolo Test QA")
            res = agent.db.buscar_documentos_similares(
                query_embedding=qe, limite=8, umbral_distancia=0.9)
            assert any(d["id"] == doc_id for d in res)
            # El documento importado no trae metadata: no debe romper la búsqueda.
            assert all(isinstance(d["metadata"], dict) for d in res)
        finally:
            agent.db.conn.execute(
                "DELETE FROM documentos_conocimiento WHERE id=?", [doc_id])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])