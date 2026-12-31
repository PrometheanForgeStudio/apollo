"""AI providers, integrations, chat and their settings."""

from prometheus.api import agent, ai, chat
from prometheus.api.ai_settings import ai_router
from prometheus.assistant.action import ask_assistant
from prometheus.features import Feature
from prometheus.tooling import Action

feature = Feature(
    routers=(ai_router, ai.router, agent.router, chat.router),
    actions=(Action("ask_assistant", ask_assistant, needs_prompt=True),),
)
