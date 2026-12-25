"""Validation handler."""

from tools.validate.godot import validate_godot_import, validate_all_models, handle_validate_godot
from tools.validate.unreal import handle_validate_unreal

__all__ = ["validate_godot_import", "validate_all_models", "handle_validate_godot", "handle_validate_unreal", "handle_validate"]


def handle_validate(args) -> int:
    """Handle validate subcommands."""
    if args.validate_cmd == "godot":
        return handle_validate_godot(args)
    elif args.validate_cmd == "unreal":
        return handle_validate_unreal(args)
    return 1