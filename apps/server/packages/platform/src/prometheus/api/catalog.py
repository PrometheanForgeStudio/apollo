"""The catalogs: what is installed, adding, updating and removing (admins only). See
prometheus.catalog."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import BaseModel, Field

from prometheus import audit, catalog
from prometheus.api.plugins import Person
from prometheus.auth.deps import AdminUser, DbSession, SettingsStore
from prometheus.identity import APP
from prometheus.sources import SourceError

router = APIRouter(prefix="/catalog", tags=["catalog"])

KindName = Annotated[str, Path(pattern=catalog.NAME)]
ItemName = Annotated[str, Path(pattern=catalog.NAME)]


class CatalogSource(BaseModel):
    kind: str = Field(pattern=catalog.NAME)
    address: str = Field(min_length=1, max_length=2000)
    ref: str = Field(default="", max_length=200)
    """A branch, tag or commit. Empty: the default branch."""
    name: str = Field(default="", max_length=64)


class CatalogApproval(BaseModel):
    hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class CatalogSettings(BaseModel):
    pinned: bool | None = None
    off: list[str] | None = Field(default=None, max_length=2000)


class CatalogOutcome(BaseModel):
    outcome: catalog.Outcome


def _try[T](change: Callable[[], T]) -> T:
    try:
        return change()
    except SourceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.get("", operation_id="listCatalog")
def list_items(_user: AdminUser, config: SettingsStore) -> list[catalog.Item]:
    return catalog.items(config.data_dir)


class CatalogSuggestion(BaseModel):
    kind: str
    address: str
    ref: str = ""
    name: str = ""
    title: str
    off: list[str] = []
    """Entries to switch off when it is added."""


@router.get("/suggested", operation_id="listCatalogSuggestions")
def list_suggestions(_user: AdminUser) -> list[CatalogSuggestion]:
    """What this app suggests. Adding one is the same as adding any other."""
    return [CatalogSuggestion(**entry) for entry in APP.catalog]


@router.post("/inspect", operation_id="inspectCatalogItem")
def inspect_item(source: CatalogSource, _user: Person, config: SettingsStore) -> catalog.Plan:
    """Fetches an item to one side, to be read before it is installed."""
    return _try(
        lambda: catalog.inspect(
            config.data_dir, source.kind, source.address.strip(), source.ref, source.name
        )
    )


@router.post("", operation_id="installCatalogItem")
def install_item(
    body: CatalogApproval, user: Person, db: DbSession, config: SettingsStore
) -> catalog.Item:
    item = _try(lambda: catalog.install(config.data_dir, body.hash))
    audit.record(db, user.user.username, "catalog.install", f"{item.kind}/{item.name}")
    return item


@router.post("/{kind}/{name}/update", operation_id="updateCatalogItem")
def update_item(
    kind: KindName, name: ItemName, user: Person, db: DbSession, config: SettingsStore
) -> CatalogOutcome:
    outcome = _try(lambda: catalog.update(config.data_dir, kind, name))
    if outcome == "updated":
        audit.record(db, user.user.username, "catalog.update", f"{kind}/{name}")
    return CatalogOutcome(outcome=outcome)


@router.post(
    "/{kind}/{name}/rollback",
    operation_id="rollbackCatalogItem",
    status_code=status.HTTP_204_NO_CONTENT,
)
def rollback_item(
    kind: KindName, name: ItemName, user: Person, db: DbSession, config: SettingsStore
) -> None:
    _try(lambda: catalog.rollback(config.data_dir, kind, name))
    audit.record(db, user.user.username, "catalog.rollback", f"{kind}/{name}")


@router.patch(
    "/{kind}/{name}", operation_id="configureCatalogItem", status_code=status.HTTP_204_NO_CONTENT
)
def configure_item(
    kind: KindName,
    name: ItemName,
    body: CatalogSettings,
    user: Person,
    db: DbSession,
    config: SettingsStore,
) -> None:
    _try(lambda: catalog.configure(config.data_dir, kind, name, pinned=body.pinned, off=body.off))
    audit.record(db, user.user.username, "catalog.configure", f"{kind}/{name}")


@router.delete(
    "/{kind}/{name}", operation_id="removeCatalogItem", status_code=status.HTTP_204_NO_CONTENT
)
def remove_item(
    kind: KindName, name: ItemName, user: Person, db: DbSession, config: SettingsStore
) -> None:
    _try(lambda: catalog.remove(config.data_dir, kind, name))
    audit.record(db, user.user.username, "catalog.remove", f"{kind}/{name}")
