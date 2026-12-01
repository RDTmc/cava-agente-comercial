"""
Módulo de embeddings para CAVA Agente Comercial.
Usa sentence-transformers local (gratis, sin API) para generar vectores.
Compatible con migración a OpenAI embeddings si se requiere.
"""

from sentence_transformers import SentenceTransformer
from typing import List, Union
import numpy as np
import logging

logger = logging.getLogger(__name__)

# Modelo recomendado: multilingüe, 384 dims, rápido y bueno para español
# Alternativas: 'intfloat/multilingual-e5-base' (768 dims), 'BAAI/bge-m3' (1024 dims)
MODELO_EMBEDDINGS_DEFAULT = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIMENSION_ESPERADA = 384  # Ajustar si cambias modelo


class EmbeddingsManager:
    """Generador de embeddings local con cache simple."""

    def __init__(self, modelo: str = MODELO_EMBEDDINGS_DEFAULT):
        self.modelo_nombre = modelo
        self._modelo: SentenceTransformer = None
        self._dimension = DIMENSION_ESPERADA

    @property
    def modelo(self) -> SentenceTransformer:
        """Carga perezosa del modelo."""
        if self._modelo is None:
            logger.info(f"Cargando modelo de embeddings: {self.modelo_nombre}")
            self._modelo = SentenceTransformer(self.modelo_nombre)
            # Verificar dimensión real
            test_emb = self._modelo.encode(["test"])
            self._dimension = test_emb.shape[1]
            logger.info(f"Modelo cargado. Dimensión: {self._dimension}")
        return self._modelo

    @property
    def dimension(self) -> int:
        """Dimensión del vector (se conoce tras primera codificación)."""
        if self._modelo is None:
            _ = self.modelo  # fuerza carga
        return self._dimension

    def codificar(self, textos: Union[str, List[str]]) -> List[List[float]]:
        """
        Codificar uno o varios textos a vectores.
        Retorna lista de listas de floats (compatible con DuckDB FLOAT[n]).
        """
        if isinstance(textos, str):
            textos = [textos]

        # sentence-transformers retorna numpy array (n, dim)
        embeddings = self.modelo.encode(textos, normalize_embeddings=True)
        # Convertir a lista de listas de floats puros de Python
        return [emb.astype(float).tolist() for emb in embeddings]

    def codificar_uno(self, texto: str) -> List[float]:
        """Codificar un solo texto, retorna vector plano."""
        return self.codificar(texto)[0]

    def similitud_coseno(self, vec1: List[float], vec2: List[float]) -> float:
        """Calcular similitud coseno entre dos vectores (0 a 1).

        Maneja vectores vacíos y normas cero devolviendo 0.0 en lugar de
        lanzar excepción o dividir por cero.
        """
        if not vec1 or not vec2:
            return 0.0
        a = np.array(vec1, dtype=float)
        b = np.array(vec2, dtype=float)
        if a.shape != b.shape:
            return 0.0
        norma_a = float(np.linalg.norm(a))
        norma_b = float(np.linalg.norm(b))
        if norma_a == 0.0 or norma_b == 0.0:
            return 0.0
        return float(np.dot(a, b) / (norma_a * norma_b))


# Instancia global singleton
_embeddings_instance: EmbeddingsManager = None


def get_embeddings(modelo: str = MODELO_EMBEDDINGS_DEFAULT) -> EmbeddingsManager:
    """Obtener instancia singleton del gestor de embeddings."""
    global _embeddings_instance
    if _embeddings_instance is None:
        _embeddings_instance = EmbeddingsManager(modelo)
    return _embeddings_instance


# Funciones de conveniencia para uso directo
def embed_text(text: str) -> List[float]:
    """Codificar un texto individual."""
    return get_embeddings().codificar_uno(text)


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Codificar múltiples textos en batch."""
    return get_embeddings().codificar(texts)