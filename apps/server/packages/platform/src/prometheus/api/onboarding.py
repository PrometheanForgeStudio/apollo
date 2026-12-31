"""Whether the first admin has been through the setup guide."""

from fastapi import APIRouter
from pydantic import BaseModel

from prometheus import audit
from prometheus.api.settings import load_onboarding, save_onboarding
from prometheus.auth.deps import AdminUser, DbSession

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


class Onboarding(BaseModel):
    completed: bool = False


@router.get("", operation_id="getOnboarding")
def get_onboarding(_: AdminUser, db: DbSession) -> Onboarding:
    return load_onboarding(db, Onboarding)


@router.put("", operation_id="setOnboarding")
def set_onboarding(body: Onboarding, me: AdminUser, db: DbSession) -> Onboarding:
    """Finish or skip the guide, or ask for it again."""
    save_onboarding(db, body)
    audit.record(db, me.user.username, "settings.onboarding")
    return body
