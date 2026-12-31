"""The assistant as an automation action: run a prompt, keep the answer as a chat.

Nobody is there to approve, so it gets only the tools that need no approval: it can look
but not change. No memory, integrations, or web search.
"""

import secrets

from fastapi import FastAPI
from sqlmodel import Session

from prometheus.api.ai_settings import load_ai_settings
from prometheus.assistant import chat, history
from prometheus.db.models import AiConversation
from prometheus.jobs import Job
from prometheus.tooling import ToolContext, changes


async def ask_assistant(app: FastAPI, who: ToolContext, prompt: str, job: Job) -> None:
    from prometheus.api.chat import build_agent, build_model

    with Session(who.engine) as db:
        settings = load_ai_settings(db)
        if settings.default_model is None:
            raise RuntimeError("Set a default model in Settings → AI first")
        # Without `asks`, whatever an external agent asks permission for is denied.
        agent = build_agent(app, db, settings.default_model)
        model = None
        if agent is None:
            _, model = build_model(db, app.state.secret_box, settings.default_model)
        conversation = AiConversation(
            id=secrets.token_urlsafe(16), user_id=who.user_id, title=job.title
        )
        db.add(conversation)
        db.commit()
        conversation_id = conversation.id

    errors: list[str] = []

    def emit(event: str, data: object) -> None:
        if event == "tool":
            job.log(f"Used {data['name']}")  # type: ignore[index]
        elif event == "error":
            errors.append(str(data))

    await chat.run_turn(
        chat.Request(
            conversation_id=conversation_id,
            context=who,
            model=model,
            agent=agent,
            title_model=None,
            advisor_model=None,
            tools=[t for t in app.state.tools if not changes(t)],
            integrations=[],
            box=app.state.secret_box,
            memory=False,
            web_search=False,
            messages=[],
            prompt=prompt,
            spend_limit=settings.spend_limit_usd,
            thinking=settings.thinking,
        ),
        emit,
    )
    with Session(who.engine) as db:
        row = db.get(AiConversation, conversation_id)
        for message in history.ui_messages(history.load(row.history if row else None)):
            if message.role == "assistant":
                for part in message.parts:
                    if part.type == "text":
                        job.log(part.text)
    if errors:
        raise RuntimeError(errors[0])
