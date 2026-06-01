from abc import ABC, abstractmethod
from typing import Any
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from core.config import settings
import logging

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Abstract base class for all ConfidenceReach agents.
    Every agent gets a ChatOllama instance and a standard run() interface.
    """

    # CRITICAL FIX: Ensure the constructor explicitly accepts model and temperature parameters!
    def __init__(self, model: str = None, temperature: float = 0.7):
        self.model = model or settings.OLLAMA_MODEL
        self.temperature = temperature
        self.llm = ChatOllama(
            model=self.model,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=self.temperature,
            # Optimizations to prevent local compute lag loops
            num_predict=800,
            num_ctx=3076,
            num_thread=4,
            repeat_penalty=1.2
        )

    def _invoke(self, system_prompt: Any, user_prompt: Any) -> str:
        """
        Send a system + user message to Ollama and return the text response.
        Explicitly converts objects/dicts to clean strings to prevent formatting crashes.
        """
        if isinstance(system_prompt, dict):
            system_prompt = "\n".join([f"{k}: {v}" for k, v in system_prompt.items()])
        else:
            system_prompt = str(system_prompt)

        if isinstance(user_prompt, dict):
            user_prompt = "\n".join([f"{k}: {v}" for k, v in user_prompt.items()])
        else:
            user_prompt = str(user_prompt)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        try:
            response = self.llm.invoke(messages)
            content = response.content.strip()
            if not content:
                raise ValueError(f"{self.__class__.__name__} got empty response from LLM.")
            return content
        except Exception as e:
            logger.error(f"{self.__class__.__name__} LLM error: {e}")
            raise

    @abstractmethod
    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        """
        Each agent reads from state, does its work, and returns
        a dict of keys to update in AgentState.
        """
        ...


class AgentInput:
    def __init__(self, user: Any = None, payload: dict = None, state: dict = None):
        self.user = user
        self.payload = payload or {}
        self.state = state or {}


class AgentOutput:
    def __init__(self, ok: bool = True, data: dict = None, error: str = ""):
        self.ok = ok
        self.data = data or {}
        self.error = error

    def model_dump(self) -> dict:
        """Returns a serializable dictionary profile of the agent output."""
        return {
            "ok": self.ok,
            "data": self.data,
            "error": self.error
        }
