"""
Memoria de corto plazo (sesión) para CAVA Agente.
Almacena historial de conversación en memoria volátil con límite de tokens/ventana.
"""

from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
import json


@dataclass
class ConversationTurn:
    """Una vuelta de conversación (user + assistant)."""
    user_message: str
    assistant_message: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    tokens_estimados: int = 0


class ShortTermMemory:
    """
    Memoria de corto plazo con ventana deslizante.
    Mantiene las últimas N interacciones o hasta límite de tokens.
    """

    def __init__(
        self,
        max_turns: int = 20,
        max_tokens: int = 8000,
        system_prompt: str = ""
    ):
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.system_prompt = system_prompt
        self.turns: List[ConversationTurn] = []
        self._tokens_actuales = 0

    def agregar_turno(self, user_msg: str, assistant_msg: str, metadata: Dict = None):
        """Añadir una interacción completa."""
        # Estimación simple de tokens (4 chars ≈ 1 token en español)
        tokens = (len(user_msg) + len(assistant_msg)) // 4

        turno = ConversationTurn(
            user_message=user_msg,
            assistant_message=assistant_msg,
            metadata=metadata or {},
            tokens_estimados=tokens
        )

        self.turns.append(turno)
        self._tokens_actuales += tokens

        # Aplicar ventana deslizante
        self._aplicar_ventana()

    def agregar_mensajes(self, mensajes: List[BaseMessage]):
        """Añadir mensajes desde formato LangChain (pares Human/AI)."""
        i = 0
        while i < len(mensajes) - 1:
            if isinstance(mensajes[i], HumanMessage) and isinstance(mensajes[i+1], AIMessage):
                self.agregar_turno(mensajes[i].content, mensajes[i+1].content)
                i += 2
            else:
                i += 1

    def _aplicar_ventana(self):
        """Mantener solo últimos N turnos y bajo límite de tokens."""
        # Por número de turnos
        while len(self.turns) > self.max_turns:
            removido = self.turns.pop(0)
            self._tokens_actuales -= removido.tokens_estimados

        # Por tokens
        while self._tokens_actuales > self.max_tokens and self.turns:
            removido = self.turns.pop(0)
            self._tokens_actuales -= removido.tokens_estimados

    def obtener_historial(self, ultimos: int = None) -> List[BaseMessage]:
        """Obtener historial en formato LangChain messages."""
        turns = self.turns[-ultimos:] if ultimos else self.turns
        mensajes = []

        if self.system_prompt:
            mensajes.append(SystemMessage(content=self.system_prompt))

        for turno in turns:
            mensajes.append(HumanMessage(content=turno.user_message))
            mensajes.append(AIMessage(content=turno.assistant_message))

        return mensajes

    def obtener_contexto_texto(self, ultimos: int = 5) -> str:
        """Obtener contexto como texto plano para prompts."""
        turns = self.turns[-ultimos:]
        lineas = []
        for t in turns:
            lineas.append(f"Usuario: {t.user_message}")
            lineas.append(f"Asistente: {t.assistant_message}")
        return "\n".join(lineas)

    def obtener_ultimo_turno(self) -> Optional[ConversationTurn]:
        """Obtener la última interacción."""
        return self.turns[-1] if self.turns else None

    def limpiar(self):
        """Limpiar memoria completa."""
        self.turns = []
        self._tokens_actuales = 0

    def estadisticas(self) -> Dict:
        return {
            "total_turns": len(self.turns),
            "tokens_estimados": self._tokens_actuales,
            "max_turns": self.max_turns,
            "max_tokens": self.max_tokens,
            "porcentaje_uso_tokens": round(self._tokens_actuales / self.max_tokens * 100, 1) if self.max_tokens > 0 else 0
        }


# Instancia global por sesión (en producción usar session_id)
_memoria_sesion: Optional[ShortTermMemory] = None


def get_memoria_corta(
    max_turns: int = 20,
    max_tokens: int = 8000,
    system_prompt: str = ""
) -> ShortTermMemory:
    """Obtener o crear instancia de memoria de corto plazo."""
    global _memoria_sesion
    if _memoria_sesion is None:
        _memoria_sesion = ShortTermMemory(max_turns, max_tokens, system_prompt)
    return _memoria_sesion


def reset_memoria_corta():
    """Reiniciar memoria de sesión (útil para tests/nueva conversación)."""
    global _memoria_sesion
    _memoria_sesion = None