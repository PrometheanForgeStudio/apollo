"""The asset library: assets, versions, artifacts. Plain JSON files (ADR 0003).

    <library>/<asset-id>/asset.json        apollo.asset/1
    <library>/<asset-id>/v0001/version.json apollo.version/1 (the per-version manifest)
    <library>/<asset-id>/v0001/stages/<stage-id>/...
    <library>/<asset-id>/exports/<engine>/<version>/...
"""

from __future__ import annotations

import shutil
from pathlib import Path

from hephaestus import profile
from hephaestus.storage import lock_held, new_id, now, read_json, write_json

ASSET_SCHEMA = profile.schema("asset")
VERSION_SCHEMA = profile.schema("version")
LEVELS = ("draft", "generated", "processed", "validated", "engine-verified", "exported")


def library_dir() -> Path:
    """APOLLO_LIBRARY, else <source_assets>/library from the project config, else ~/apollo/source-assets/library."""
    override = profile.env("LIBRARY")
    if override:
        return Path(override).expanduser()
    try:
        from hephaestus.lib.config import get_config
        cfg = get_config()
        return Path(str(cfg.get("source_assets") or profile.home() / "source-assets")).expanduser() / "library"
    except Exception:
        return profile.home() / "source-assets" / "library"


class AssetNotFound(KeyError):
    pass


class Library:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else library_dir()

    def asset_dir(self, asset_id: str) -> Path:
        if not asset_id or "/" in asset_id or "\\" in asset_id or asset_id.startswith("."):
            raise AssetNotFound(asset_id)
        return self.root / asset_id

    # --- assets -----------------------------------------------------------------------------------

    def create(self, name: str, category: str | None = None, engine: str | None = None, brief: str = "",
               tags: list[str] | None = None) -> dict:
        """`category` and `engine` default to the app's first; an app with no game engines has none."""
        app = profile.current()
        category = category or next(iter(app.categories), "")
        engine = engine or next(iter(app.engines), "")
        if category not in app.categories:
            raise ValueError(f"category must be one of {', '.join(app.categories)}")
        if engine not in (app.engines or ("",)):
            raise ValueError(f"engine must be one of {', '.join(app.engines)}")
        if not name.strip():
            raise ValueError("give the asset a name")
        asset_id = new_id(name)
        record = {"schema": ASSET_SCHEMA, "id": asset_id, "name": name.strip(), "category": category,
                  "engine": engine, "brief": brief, "tags": tags or [], "created_at": now(), "updated_at": now(),
                  "versions": [], "latest": None, "approved": None}
        write_json(self.asset_dir(asset_id) / "asset.json", record)
        return record

    def get(self, asset_id: str) -> dict:
        path = self.asset_dir(asset_id) / "asset.json"
        if not path.exists():
            raise AssetNotFound(asset_id)
        return read_json(path)

    def save(self, record: dict) -> None:
        record["updated_at"] = now()
        write_json(self.asset_dir(record["id"]) / "asset.json", record)

    def list(self) -> list[dict]:
        if not self.root.is_dir():
            return []
        out = []
        for d in self.root.iterdir():
            f = d / "asset.json"
            if f.is_file():
                try:
                    out.append(read_json(f))
                except (OSError, ValueError):
                    continue
        out.sort(key=lambda a: a.get("updated_at", ""), reverse=True)
        return out

    # --- what an asset is for -----------------------------------------------------------------------

    META = ("name", "category", "brief", "tags", "kind", "target", "tier", "style", "derived_from")

    def check_meta(self, changes: dict) -> None:
        for key, value in changes.items():
            if key not in self.META:
                raise ValueError(f"cannot set {key}; only {', '.join(self.META)}")
            app = profile.current()
            choices = {"category": app.categories, **app.choices}
            if key in choices and value not in (*choices[key], "", None):
                raise ValueError(f"{key} must be one of {', '.join(choices[key])}")
            if key == "name" and not str(value or "").strip():
                raise ValueError("give the asset a name")
            if key == "tags" and not (isinstance(value, list) and len(value) <= 30
                                      and all(isinstance(t, str) and len(t) <= 60 for t in value)):
                raise ValueError("tags is a list of at most 30 short words")
            if key in ("brief", "style") and len(str(value or "")) > 4000:
                raise ValueError(f"{key} is too long")

    def update(self, asset_id: str, changes: dict) -> dict:
        self.check_meta(changes)
        record = self.get(asset_id)
        record.update(changes)
        self.save(record)
        return record

    def defaults(self, changes: dict | None = None) -> dict:
        """The project's target, tier and style, used by assets that say none of their own."""
        path = self.root / "settings.json"
        record = read_json(path) if path.is_file() else {}
        if changes is not None:
            if set(changes) - {"target", "tier", "style"}:
                raise ValueError("the project's defaults are target, tier and style")
            self.check_meta(changes)
            record = {k: v for k, v in (record | changes).items() if v}
            write_json(path, record)
        return record

    # --- versions ---------------------------------------------------------------------------------

    def version_dir(self, asset_id: str, version: str) -> Path:
        if not version.startswith("v") or not version[1:].isdigit():
            raise ValueError(f"bad version {version!r}")
        return self.asset_dir(asset_id) / version

    def new_version(self, asset_id: str, pipeline: str, params: dict, parent: str | None = None) -> dict:
        asset = self.get(asset_id)
        number = len(asset["versions"]) + 1
        version = f"v{number:04d}"
        while self.version_dir(asset_id, version).exists():
            number += 1
            version = f"v{number:04d}"
        record = {"schema": VERSION_SCHEMA, "asset_id": asset_id, "version": version, "parent": parent,
                  "pipeline": pipeline, "params": params, "status": "planned", "level": "draft",
                  "created_at": now(), "started_at": None, "ended_at": None,
                  "plan": [], "stages": {}, "artifacts": {}, "validation": None, "licence": None,
                  "approvals": [], "external_services": [], "error": None}
        self.save_version(record)
        asset["versions"].append(version)
        asset["latest"] = version
        self.save(asset)
        return record

    def get_version(self, asset_id: str, version: str) -> dict:
        path = self.version_dir(asset_id, version) / "version.json"
        if not path.exists():
            raise AssetNotFound(f"{asset_id}/{version}")
        return read_json(path)

    def save_version(self, record: dict) -> None:
        write_json(self.version_dir(record["asset_id"], record["version"]) / "version.json", record)

    def interrupted(self, asset_id: str, version: str) -> bool:
        """True when a `running` version's process is gone.

        A version is `running` while its run holds <version>/.lock. If that process died
        (killed, machine lost, or the web app was stopped) the record was never finished:
        the version stays `running` forever and `asset resume` is what continues it.
        """
        try:
            vdir = self.version_dir(asset_id, version)
        except (AssetNotFound, ValueError):
            return False
        lock = vdir / ".lock"
        try:
            int(lock.read_text().split()[0])
            return not lock_held(lock)
        except (OSError, ValueError, IndexError):
            return False

    def delete(self, asset_id: str) -> Path:
        """Remove the asset directory and every version and artifact under it.

        Returns the path that was removed. Raises AssetNotFound when the asset
        does not exist. Deleting is permanent: exports copied out to a game
        repo (``asset export --to``) are untouched, Apollo never writes there.
        """
        d = self.asset_dir(asset_id)  # validates the id; AssetNotFound on bad ids
        if not (d / "asset.json").exists():
            raise AssetNotFound(asset_id)
        shutil.rmtree(d)
        return d

    def pending_approvals(self, asset_id: str, version: str | None = None) -> list[dict]:
        """The approval gates still awaiting a decision for a version (default: latest)."""
        asset = self.get(asset_id)
        if version is None:
            version = asset.get("latest")
        if not version:
            return []
        record = self.get_version(asset_id, version)
        from hephaestus.approvals import pending_approvals

        return pending_approvals(record)

    def summary(self, asset_id: str) -> dict:
        """The asset with its latest version's status, level and main artifact."""
        asset = self.get(asset_id)
        latest = None
        if asset.get("latest"):
            try:
                v = self.get_version(asset_id, asset["latest"])
                main = v.get("main_artifact")
                latest = {"version": v["version"], "status": v["status"], "level": v["level"],
                          "pipeline": v["pipeline"], "ended_at": v.get("ended_at"),
                          "licence": (v.get("licence") or {}).get("classification"),
                          "main_artifact": v["artifacts"].get(main) if main else None,
                          "thumbnail": v["artifacts"].get("preview:png"),
                          "interrupted": self.interrupted(asset_id, v["version"])}
            except AssetNotFound:
                pass
        return {**asset, "latest_version": latest}
