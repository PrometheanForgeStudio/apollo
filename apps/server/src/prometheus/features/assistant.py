"""AI providers, integrations, chat and their settings."""

from prometheus.api import agent, ai, chat
from prometheus.api.settings import ai_router
from prometheus.assistant.action import ask_assistant
from prometheus.automation import Action
from prometheus.features import Feature

feature = Feature(
    routers=(ai_router, ai.router, agent.router, chat.router),
    actions=(Action("ask_assistant", ask_assistant, needs_prompt=True),),
)
