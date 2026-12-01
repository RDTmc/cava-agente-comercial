"""
Callback handler de LangChain para streaming de tokens en Streamlit.
Permite mostrar la respuesta del LLM token a token en tiempo real.
"""

from typing import Any, List
from langchain_core.callbacks.base import BaseCallbackHandler


class StreamlitCallbackHandler(BaseCallbackHandler):
    """
    Callback handler que acumula tokens del LLM y los pone disponibles
    para renderizado progresivo en Streamlit.
    """

    def __init__(self):
        self.tokens: List[str] = []
        self.final_text: str = ""

    def on_llm_start(
        self, serialized: dict[str, Any], prompts: list[str], **kwargs: Any
    ) -> None:
        """Se invoca al iniciar la llamada al LLM."""
        self.tokens = []
        self.final_text = ""

    def on_llm_new_token(self, token: str, **kwargs: Any) -> None:
        """Se invoca por cada nuevo token generado."""
        self.tokens.append(token)
        self.final_text += token

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        """Se invoca al finalizar la llamada al LLM."""
        pass

    def on_llm_error(self, error: BaseException, **kwargs: Any) -> None:
        """Se invoca si hay error en el LLM."""
        pass

    def get_text(self) -> str:
        """Retorna el texto acumulado hasta ahora."""
        return self.final_text

    def get_tokens(self) -> List[str]:
        """Retorna la lista de tokens."""
        return self.tokens

    def reset(self) -> None:
        """Reinicia el acumulador de tokens."""
        self.tokens = []
        self.final_text = ""


# Instancia global del handler (se reinicia por mensaje)
stream_handler = StreamlitCallbackHandler()
