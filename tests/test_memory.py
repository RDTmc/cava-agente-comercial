"""
Tests unitarios para Memoria (Corto y Largo Plazo).
"""

import pytest
from src.rag.database import init_db
from src.agent.memory.short_term import ShortTermMemory
from src.agent.memory.long_term import LongTermMemory
from src.rag.embeddings import get_embeddings


@pytest.fixture(scope="module")
def db():
    return init_db("data/cava.duckdb")


@pytest.fixture(scope="module")
def embeddings():
    return get_embeddings()


class TestShortTermMemory:
    """Tests para memoria de corto plazo."""

    def test_agregar_turno(self):
        mem = ShortTermMemory(max_turns=5, max_tokens=1000)
        mem.agregar_turno("Hola", "¡Hola! ¿En qué puedo ayudarte?")
        assert len(mem.turns) == 1
        assert mem.turns[0].user_message == "Hola"

    def test_ventana_deslizante_turnos(self):
        mem = ShortTermMemory(max_turns=3, max_tokens=10000)
        for i in range(5):
            mem.agregar_turno(f"User {i}", f"Assistant {i}")
        assert len(mem.turns) == 3  # Solo últimos 3

    def test_ventana_deslizante_tokens(self):
        mem = ShortTermMemory(max_turns=100, max_tokens=50)  # Muy bajo
        mem.agregar_turno("Hola " * 20, "Respuesta " * 20)  # ~100 tokens
        mem.agregar_turno("Hola", "Respuesta")
        # Debe haber removido el primero por tokens
        assert mem._tokens_actuales <= 50

    def test_obtener_historial_langchain(self):
        mem = ShortTermMemory(max_turns=10)
        mem.agregar_turno("Hola", "¡Hola!")
        mem.agregar_turno("¿Cómo estás?", "Bien, gracias")
        historial = mem.obtener_historial()
        assert len(historial) == 4  # 2 Human + 2 AI
        from langchain_core.messages import HumanMessage, AIMessage
        assert isinstance(historial[0], HumanMessage)
        assert isinstance(historial[1], AIMessage)

    def test_obtener_contexto_texto(self):
        mem = ShortTermMemory(max_turns=10)
        mem.agregar_turno("Hola", "¡Hola!")
        ctx = mem.obtener_contexto_texto(ultimos=1)
        assert "Hola" in ctx
        assert "¡Hola!" in ctx

    def test_estadisticas(self):
        mem = ShortTermMemory(max_turns=10, max_tokens=1000)
        mem.agregar_turno("Hola", "¡Hola!")
        stats = mem.estadisticas()
        assert stats["total_turns"] == 1
        assert stats["tokens_estimados"] > 0


class TestLongTermMemory:
    """Tests para memoria de largo plazo."""

    def test_guardar_y_buscar_hecho_semantico(self, db, embeddings):
        mem = LongTermMemory(db, embeddings)
        from src.agent.memory.long_term import HechoSemantico
        
        hecho = HechoSemantico(
            entidad_tipo="empresa",
            entidad_nombre="TestCorp",
            hecho="TestCorp usa packaging biodegradable",
            confianza=0.9,
            fuente="test"
        )
        hecho_id = mem.guardar_hecho(hecho)
        assert hecho_id > 0

        # Buscar por entidad
        resultados = mem.buscar_hechos_por_entidad("empresa", "TestCorp")
        assert len(resultados) >= 1
        assert resultados[0]["hecho"] == "TestCorp usa packaging biodegradable"

    def test_buscar_hechos_semanticos_por_similitud(self, db, embeddings):
        mem = LongTermMemory(db, embeddings)
        resultados = mem.buscar_hechos_semanticos("packaging biodegradable", limite=5)
        assert isinstance(resultados, list)
        for r in resultados:
            assert "hecho" in r
            assert "distancia" in r

    def test_registrar_ejecucion(self, db, embeddings):
        mem = LongTermMemory(db, embeddings)
        exec_id = mem.registrar_ejecucion(
            agente="investigador",
            tarea="test_unitario",
            entrada={"lead_id": 1},
            salida={"resultado": "ok"},
            herramientas_usadas=["consultar_lead"],
            tokens_entrada=100,
            tokens_salida=50,
            latencia_ms=500,
            modelo_usado="mock-test"
        )
        assert exec_id > 0

    def test_obtener_historial_agente(self, db, embeddings):
        mem = LongTermMemory(db, embeddings)
        historial = mem.obtener_historial_agente("investigador", limite=10)
        assert isinstance(historial, list)

    def test_estadisticas_uso(self, db, embeddings):
        mem = LongTermMemory(db, embeddings)
        stats = mem.obtener_estadisticas_uso("investigador", dias=7)
        assert "total_ejecuciones" in stats
        assert "tasa_exito" in stats


if __name__ == "__main__":
    pytest.main([__file__, "-v"])