"""
Tests unitarios para Tools.
"""

import pytest
from src.rag.database import init_db
from src.tools import (
    consultar_lead,
    actualizar_crm,
    generar_propuesta,
    validar_politica,
    notificar_cliente,
    buscar_casos
)


@pytest.fixture(scope="module")
def db():
    """Fixture de base de datos para tests."""
    return init_db("data/cava.duckdb")


class TestConsultarLead:
    """Tests para consultar_lead."""

    def test_consultar_por_empresa_id(self, db):
        result = consultar_lead.func(db, empresa_id=1)
        assert "empresa" in result
        assert result["empresa"]["id"] == 1
        assert "contactos" in result
        assert "oportunidades" in result
        assert "prioridad_score" in result

    def test_consultar_por_nombre_empresa(self, db):
        result = consultar_lead.func(db, nombre_empresa="Agrícola")
        assert "empresa" in result
        assert "Agrícola" in result["empresa"]["nombre"]

    def test_consultar_inexistente(self, db):
        result = consultar_lead.func(db, empresa_id=99999)
        assert "error" in result


class TestBuscarCasos:
    """Tests para buscar_casos."""

    def test_buscar_por_oportunidad(self, db):
        cases = buscar_casos.func(db, oportunidad_id=1, limite=3)
        assert isinstance(cases, list)
        for c in cases:
            assert "titulo" in c
            assert "similitud" in c
            assert "relevancia" in c

    def test_buscar_por_query_libre(self, db):
        cases = buscar_casos.func(db, query="packaging sostenible", limite=3)
        assert isinstance(cases, list)
        # Debe encontrar el caso de Snacks Saludables


class TestActualizarCRM:
    """Tests para actualizar_crm."""

    def test_registrar_actividad_verde(self, db):
        result = actualizar_crm.func(db, "registrar_actividad", {
            "oportunidad_id": 1,
            "tipo": "nota_interna",
            "contenido": "Test unitario",
            "direccion": "saliente"
        }, usuario="test")
        assert result["exito"] is True
        assert result["autonomia"]["nivel"] == "VERDE"

    def test_crear_empresa(self, db):
        result = actualizar_crm.func(db, "crear_empresa", {
            "nombre": "Empresa Test Pytest",
            "industria": "Test",
            "tamaño": "pequeña",
            "region": "Metropolitana",
            "fuente_origen": "test"
        })
        assert result["exito"] is True
        assert "empresa_id" in result["resultado"]
        # Limpieza: no dejar basura de test en la BD real
        db.conn.execute(
            "DELETE FROM empresas WHERE id = ?",
            [result["resultado"]["empresa_id"]]
        )


class TestGenerarPropuesta:
    """Tests para generar_propuesta."""

    def test_generar_propuesta_branding(self, db):
        result = generar_propuesta.func(db, oportunidad_id=1, plantilla_id=1)
        assert "propuesta_id" in result
        assert "contenido_markdown" in result
        assert "variables_usadas" in result
        assert result["estado"] == "borrador"


class TestValidarPolitica:
    """Tests para validar_politica."""

    def test_validar_propuesta_sin_errores(self, db):
        result = validar_politica.func(db, "propuesta", {
            "monto_total": 15_000_000,
            "descuento_porcentaje": 5,
            "cuotas": 3,
            "tipo_proyecto": "branding"
        })
        assert result["valido"] is True

    def test_validar_descuento_excesivo(self, db):
        result = validar_politica.func(db, "descuento", {
            "descuento_porcentaje": 20,
            "monto_original": 10_000_000
        })
        assert result["valido"] is False
        assert any("aprobación" in e for e in result["errores"])


class TestNotificarCliente:
    """Tests para notificar_cliente."""

    def test_notificar_seguimiento(self, db):
        result = notificar_cliente.func(db, oportunidad_id=1, tipo_mensaje="seguimiento")
        assert result["enviado"] is True
        assert "actividad_id" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])