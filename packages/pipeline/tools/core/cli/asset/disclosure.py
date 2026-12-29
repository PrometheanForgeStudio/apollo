"""The Steam AI-content report of one asset."""

from __future__ import annotations

import json
from pathlib import Path

from tools.core.cli.output import emit


def write_report(args, lib) -> int:
    from tools.core.disclosure import asset_disclosure, disclosure_markdown

    version = args.version
    report = asset_disclosure(args.id, version, lib)
    dest = Path(args.to).expanduser()
    dest.mkdir(parents=True, exist_ok=True)

    fmt = args.format
    wrote: list[str] = []
    if fmt in ("json", "both"):
        jp = dest / "report.json"
        jp.write_text(json.dumps(report, indent=2) + "\n")
        wrote.append(str(jp))
    if fmt in ("md", "both"):
        # disclosure_markdown expects a library-shaped report; wrap the single-asset one.
        library_report = {
            "release": {
                "assets": 1 if report["exported_versions"] else 0,
                "assets_with_generative_ai": report["summary"]["any_generative_ai"],
                "assets_with_blocked_licence": report["summary"]["any_blocked_licence"],
                "steam_ai_disclosure_required": report["summary"]["steam_ai_disclosure_required"],
            },
            "assets": [report],
        }
        mp = dest / "report.md"
        mp.write_text(disclosure_markdown(library_report) + "\n")
        wrote.append(str(mp))

    if args.json:
        emit(report, True, "")
    else:
        sm = report["summary"]
        print(
            f"{args.id}: {len(report['exported_versions'])} exported version(s); "
            f"generative AI: {'yes' if sm['any_generative_ai'] else 'no'}; "
            f"blocked licence: {'yes' if sm['any_blocked_licence'] else 'no'}"
        )
        for w in wrote:
            print(f"Wrote {w}")
    return 0
