"""Validation handler."""

from apollo_games.validate.godot import validate_godot_import, validate_all_models, handle_validate_godot

__all__ = ["validate_godot_import", "validate_all_models", "handle_validate_godot", "handle_validate"]


def handle_validate(args) -> int:
    """Handle validate subcommands."""
    if args.validate_cmd == "godot":
        return handle_validate_godot(args)
    return 1