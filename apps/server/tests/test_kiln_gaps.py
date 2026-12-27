"""A chat per asset, its cost, and pins that stay with a bone."""

from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from prometheus.db.models import AiConversation
from prometheus.studio import conversations


def test_a_chat_per_asset_and_what_they_cost(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db:
        for n, cost in enumerate([0.1, 0.3, 0.0]):
            db.add(AiConversation(id=f"c{n}", user_id=1, cost_usd=cost))
            db.commit()
            conversations.keep(db, tmp_path, 1, "game", f"asset-{n}", f"c{n}")
        assert conversations.get(db, tmp_path, 1, "game", "asset-0") == "c0"
        assert conversations.get(db, tmp_path, 2, "game", "asset-0") is None
        assert conversations.get(db, tmp_path, 1, "other", "asset-0") is None
        # Two priced chats are too few to say anything.
        assert conversations.estimate(db, tmp_path) is None
        db.add(AiConversation(id="c3", user_id=1, cost_usd=0.2))
        db.commit()
        conversations.keep(db, tmp_path, 1, "game", "asset-3", "c3")
        assert conversations.estimate(db, tmp_path) == {"low": 0.1, "high": 0.3, "chats": 3}
        db.delete(db.get(AiConversation, "c0"))
        db.commit()
        assert conversations.get(db, tmp_path, 1, "game", "asset-0") is None
