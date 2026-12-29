"""Change requests pinned on an asset."""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.core import notes
from tools.core.assets import AssetNotFound, Library
from tools.core.cli.output import emit

COMMANDS = ("note",)


def add(asub) -> None:
    no = asub.add_parser("note", help="Change requests pinned on an asset")
    nsub = no.add_subparsers(dest="note_cmd", required=True)
    nl = nsub.add_parser("list", help="An asset's notes and whether each was acted on")
    na = nsub.add_parser("add", help="Write a note about a version")
    nr = nsub.add_parser("reply", help="Add to a note's thread")
    ns = nsub.add_parser("set", help="Mark a note open, done or declined")
    for p in (nl, na, nr, ns):
        p.add_argument("id")
        p.add_argument("--json", action="store_true")
    na.add_argument("--version", required=True)
    na.add_argument("--text", required=True)
    na.add_argument("--point", help="x,y,z on the model (glTF: y up)")
    na.add_argument("--detail", help="JSON: normal, object, material, camera of the pin")
    na.add_argument("--by", default="")
    nr.add_argument("note")
    nr.add_argument("--text", required=True)
    nr.add_argument("--by", default="")
    ns.add_argument("note")
    ns.add_argument("status", choices=("open", "done", "declined"))
    ns_ = nsub.add_parser("shot", help="Keep the screenshot a note was written from")
    ns_.add_argument("id")
    ns_.add_argument("note")
    ns_.add_argument("file")
    ns_.add_argument("--closeup", action="store_true", help="The close-up of the pin")
    ns_.add_argument("--json", action="store_true")


def run(args: argparse.Namespace, lib: Library) -> int:
    try:
        if args.note_cmd == "list":
            data = notes.listing(lib, args.id)
            emit(
                data,
                args.json,
                "\n".join(f"{n['id']} {n['state']:<8} {n['version']}  {n['text']}" for n in data) or "No notes.",
            )
            return 0
        if args.note_cmd == "shot":
            notes.attach(lib, args.id, args.note, Path(args.file), args.closeup)
            emit({"ok": True}, args.json, "kept")
            return 0
        if args.note_cmd == "add":
            note = notes.add(lib, args.id, args.version, args.text, args.point, args.by, args.detail)
        elif args.note_cmd == "reply":
            note = notes.update(lib, args.id, args.note, reply=args.text, by=args.by)
        else:
            note = notes.update(lib, args.id, args.note, status=args.status)
    except (AssetNotFound, ValueError) as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit(note, args.json, f"{note['id']}: {note['status']}")
    return 0
