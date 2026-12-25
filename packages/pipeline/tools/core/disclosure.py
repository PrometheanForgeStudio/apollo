"""Steam AI-content disclosure export (Milestone D9).

From each exported asset's provenance (provider, model, licence records), list which shipped
assets were made or changed with generative AI, and how, as Steam's Content Survey asks.

Deterministic compilers (KILN, PAGAN, SEGAN, Blender scripts) are listed as tools, not generative
AI. A provider marks itself generative_ai (see Provider.generative_ai / is_generative_ai) when its
output is model-generated.

Output: a JSON report (machine readable) and a Markdown report (for the Steam Content Survey).
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from tools.core.assets import Library
from tools.core.licensing import CLASSIFICATIONS, combine, worst
from tools.core.storage import now, read_json
from tools.core.providers import default_registry


def _ranked() -> tuple[str, ...]:
    return CLASSIFICATIONS


def _component_line(c: dict[str, Any]) -> str:
    parts = [c.get("component", "")]
    cls = c.get("classification")
    if cls:
        parts.append(f"[{cls}]")
    code = c.get("code_licence")
    wl = c.get("weights_licence")
    lic = []
    if code:
        lic.append(f"code: {code}")
    if wl:
        lic.append(f"weights: {wl}")
    if lic:
        parts.append("; ".join(lic))
    terms = c.get("output_terms")
    if terms:
        parts.append(terms)
    url = c.get("source_url")
    if url:
        parts.append(url)
    return " — ".join(p for p in parts if p)


def _stage_providers(record: dict[str, Any]) -> list[dict[str, Any]]:
    """The providers that ran in this version, deduplicated, with generative-ai flag."""
    out: dict[str, dict[str, Any]] = {}
    # A repaired version also owes what made the mesh it started from.
    for stage in record.get("reused_plan", []) + record.get("plan", []):
        pid = stage.get("provider")
        if not pid:
            continue
        out.setdefault(
            pid,
            {
                "provider": pid,
                "name": stage.get("provider_name") or pid,
                "version": stage.get("provider_version"),
                "capability": stage.get("capability"),
                "generative_ai": False,
                "model": stage.get("model"),
                "marks": stage.get("marks"),
            },
        )
    for art in record.get("artifacts", {}).values():
        pid = art.get("provider")
        if pid and pid in out:
            if art.get("model") and not out[pid]["model"]:
                out[pid]["model"] = art.get("model")
    return list(out.values())


def _ai_stages(registry, stage_providers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Providers among stage_providers that are generative AI, enriched with the model used."""
    ai: list[dict[str, Any]] = []
    for sp in stage_providers:
        try:
            prov = registry.get(sp["provider"])
        except KeyError:
            continue
        if prov.is_generative_ai():
            ai.append({**sp, "model": sp.get("model") or getattr(prov, "model", None)})
    return ai


def _licence_summary(record: dict[str, Any]) -> dict[str, Any]:
    """Merge the licence summary recorded on the version and on every artifact component."""
    comps: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(comp: dict[str, Any] | None) -> None:
        if not comp:
            return
        key = (comp.get("component"), comp.get("classification"), comp.get("code_licence"),
               comp.get("weights_licence"))
        if key in seen:
            return
        seen.add(key)
        comps.append(comp)

    top = record.get("licence") or {}
    add(top)
    for comp in (top.get("components") or []):
        add(comp)
    for art in record.get("artifacts", {}).values():
        lic = art.get("licence") or {}
        add(lic)
        for comp in lic.get("components") or []:
            add(comp)

    classifications = [c.get("classification") for c in comps if c.get("classification")]
    overall = worst(classifications) if classifications else "unknown"
    conditions = sorted({c for c in comps if (c.get("conditions")) for c in c.get("conditions")})

    return {
        "classification": overall,
        "blocked": overall in {"non-commercial", "territory-restricted"},
        "conditions": conditions,
        "components": comps,
    }


def asset_disclosure(asset_id: str, version: str | None = None,
                     library: Library | None = None) -> dict[str, Any]:
    """Build the disclosure record for one asset (or one exported version of it).

    Returns a dict with the asset header and a list of exported versions, each with generative-AI
    and licence findings suitable for Steam's Content Survey.
    """
    lib = library or Library()
    registry = default_registry()

    asset = lib.get(asset_id)
    versions: list[dict[str, Any]] = []

    if version:
        rec = lib.get_version(asset_id, version)
        if rec.get("exported"):
            versions.append(_version_disclosure(rec, registry))
    else:
        for v in asset.get("versions", []):
            try:
                rec = lib.get_version(asset_id, v)
            except (FileNotFoundError, KeyError):
                continue
            if rec.get("exported"):
                versions.append(_version_disclosure(rec, registry))

    any_ai = any(v["generative_ai"] for v in versions)
    any_blocked = any(v["licence"]["blocked"] for v in versions)

    return {
        "schema": "apollo.disclosure/1",
        "generated_at": now(),
        "library": str(lib.root),
        "asset": {
            "id": asset_id,
            "name": asset.get("name"),
            "category": asset.get("category"),
            "engine": asset.get("engine"),
        },
        "exported_versions": versions,
        "summary": {
            "any_generative_ai": any_ai,
            "any_blocked_licence": any_blocked,
            "steam_ai_disclosure_required": any_ai,
        },
    }


def library_disclosure(library: Library | None = None) -> dict[str, Any]:
    """Build the disclosure report for every exported asset in the library (one release)."""
    lib = library or Library()
    registry = default_registry()

    assets_out: list[dict[str, Any]] = []
    total_ai = 0
    total_blocked = 0

    for asset in lib.list():
        aid = asset["id"]
        exported: list[dict[str, Any]] = []
        for v in asset.get("versions") or []:
            try:
                rec = lib.get_version(aid, v)
            except (FileNotFoundError, KeyError):
                continue
            if rec.get("exported"):
                exported.append(_version_disclosure(rec, registry))
        if not exported:
            continue
        any_ai = any(e["generative_ai"] for e in exported)
        any_blocked = any(e["licence"]["blocked"] for e in exported)
        assets_out.append({
            "asset": {
                "id": aid,
                "name": asset.get("name"),
                "category": asset.get("category"),
                "engine": asset.get("engine"),
            },
            "exported_versions": exported,
            "summary": {
                "any_generative_ai": any_ai,
                "any_blocked_licence": any_blocked,
                "steam_ai_disclosure_required": any_ai,
            },
        })
        if any_ai:
            total_ai += 1
        if any_blocked:
            total_blocked += 1

    return {
        "schema": "apollo.disclosure/1",
        "generated_at": now(),
        "library": str(lib.root),
        "release": {
            "assets": len(assets_out),
            "assets_with_generative_ai": total_ai,
            "assets_with_blocked_licence": total_blocked,
            "steam_ai_disclosure_required": total_ai > 0,
        },
        "assets": assets_out,
    }


def _version_disclosure(record: dict[str, Any], registry) -> dict[str, Any]:
    stage_providers = _stage_providers(record)
    ai = _ai_stages(registry, stage_providers)
    licence = _licence_summary(record)

    main = record.get("main_artifact")
    main_art = record.get("artifacts", {}).get(main) if main else None

    return {
        "version": record.get("version"),
        "pipeline": record.get("pipeline"),
        "status": record.get("status"),
        "level": record.get("level"),
        "exported": record.get("exported"),
        "created_at": record.get("created_at"),
        "ended_at": record.get("ended_at"),
        "main_artifact": main_art,
        "generative_ai": bool(ai),
        "ai_providers": ai,
        "tools": [sp for sp in stage_providers if sp not in ai],
        "licence": licence,
        "validation": record.get("validation"),
        "engine_validation": record.get("engine_validation"),
    }


def disclosure_markdown(report: dict[str, Any]) -> str:
    """Render a Markdown report for the Steam Content Survey."""
    lines: list[str] = []
    rel = report.get("release", {})
    lines.append("# Steam AI-content disclosure")
    lines.append("")
    lines.append(f"Generated: {report.get('generated_at')}")
    lines.append(f"Library: {report.get('library')}")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Exported assets: {rel.get('assets')}")
    lines.append(f"- Assets made or changed with generative AI: {rel.get('assets_with_generative_ai')}")
    lines.append(f"- Assets with a blocked licence: {rel.get('assets_with_blocked_licence')}")
    lines.append(f"- Steam AI disclosure required: {'Yes' if rel.get('steam_ai_disclosure_required') else 'No'}")
    lines.append("")
    lines.append("> Deterministic compilers (KILN, PAGAN, SEGAN, Blender scripts) are listed as tools, not")
    lines.append("> generative AI. Only providers that generate output from a model count as generative AI.")
    lines.append("")

    for asset in report.get("assets", []):
        hdr = asset["asset"]
        lines.append(f"## {hdr.get('name') or hdr['id']} ({hdr['id']})")
        lines.append("")
        lines.append(f"- Category: {hdr.get('category')}")
        lines.append(f"- Engine: {hdr.get('engine')}")
        sm = asset["summary"]
        lines.append(f"- Generative AI used: {'Yes' if sm['any_generative_ai'] else 'No'}")
        lines.append(f"- Steam disclosure required for this asset: {'Yes' if sm['steam_ai_disclosure_required'] else 'No'}")
        lines.append("")
        for v in asset["exported_versions"]:
            lines.append(f"### Version {v['version']} ({v.get('pipeline')})")
            lines.append("")
            lines.append(f"- Status: {v.get('status')}, level: {v.get('level')}, exported: {v.get('exported')}")
            lines.append(f"- Created: {v.get('created_at')}")
            if v.get("generative_ai"):
                lines.append("- Made or changed with generative AI: **Yes**")
                lines.append("")
                lines.append("#### Generative-AI providers")
                for p in v["ai_providers"]:
                    model = p.get("model")
                    lines.append(f"  - {p.get('name')} ({p.get('provider')})"
                                 + (f" — model: {model}" if model else "")
                                 + (f" — version: {p.get('version')}" if p.get("version") else ""))
                lines.append("")
            else:
                lines.append("- Made or changed with generative AI: **No**")
                lines.append("")
            if v.get("tools"):
                lines.append("#### Tools used (deterministic, not generative AI)")
                for t in v["tools"]:
                    lines.append(f"  - {t.get('name')} ({t.get('provider')})"
                                 + (f" — version: {t.get('version')}" if t.get("version") else ""))
                lines.append("")
            lic = v["licence"]
            lines.append("#### Licence")
            lines.append(f"  - Overall classification: {lic.get('classification')}")
            lines.append(f"  - Blocked: {'Yes' if lic.get('blocked') else 'No'}")
            if lic.get("conditions"):
                lines.append("  - Conditions: " + "; ".join(lic["conditions"]))
            for comp in lic.get("components", []):
                lines.append("  - " + _component_line(comp))
            lines.append("")
        lines.append("--")
        lines.append("")

    return "\n".join(lines)


__all__ = ["asset_disclosure", "library_disclosure", "disclosure_markdown"]
