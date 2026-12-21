"""Unified CLI entry point for generic tools backend."""

import argparse
import sys


def _id_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--id", default=None, help="Job id (auto if omitted)")


def build_parser() -> argparse.ArgumentParser:
    """Every command and option of `python -m tools` (also read by the Studio web app)."""
    parser = argparse.ArgumentParser(
        prog="python -m tools",
        description="Unified Asset Pipeline Tools",
    )
    subparsers = parser.add_subparsers(dest="domain", required=True, help="Tool domain")

    # Manifest management
    manifest_parser = subparsers.add_parser("manifest", help="Manage manifests")
    manifest_sub = manifest_parser.add_subparsers(dest="manifest_cmd", required=True)
    manifest_sub.add_parser("list", help="List all manifests")

    create_parser = manifest_sub.add_parser("create", help="Create new manifest template")
    create_parser.add_argument("--pipeline-domain", default="asset",
                               help="Pipeline domain (asset, audio, image, level, animation, vfx, shader, physics, dialogue, ui, optimize, build, test, localization)")
    create_parser.add_argument("--output", help="Output path (default: <domain>_manifest.json)")

    validate_parser_m = manifest_sub.add_parser("validate", help="Validate manifest syntax")
    validate_parser_m.add_argument("manifest", help="Path to manifest JSON")

    # Test pipeline
    test_parser = subparsers.add_parser("test", help="Testing/QA pipeline")
    test_sub = test_parser.add_subparsers(dest="test_cmd", required=True)

    discover_parser = test_sub.add_parser("discover", help="Discover test cases")
    _id_args(discover_parser)

    unit_parser = test_sub.add_parser("unit", help="Run unit tests")
    _id_args(unit_parser)
    unit_parser.add_argument("--tags", help="Comma-separated tags filter")

    test_sub.add_parser("report", help="Generate JUnit/HTML reports")

    # Validation pipeline
    validate_parser = subparsers.add_parser("validate", help="Validate assets")
    validate_sub = validate_parser.add_subparsers(dest="validate_cmd", required=True)
    validate_sub.add_parser("godot", help="Validate GLB imports (Godot project)")
    validate_unreal = validate_sub.add_parser("unreal", help="Check the Unreal project's assets: budgets, materials, register")
    validate_unreal.add_argument("--folder", default="/Game", help="Content folder to check (default: all)")

    # Studio core: hardware, providers, pipelines, asset library
    from tools.core.cli import add_parsers as add_core_parsers
    add_core_parsers(subparsers)

    # Studio commands
    from tools.studio import add_parser as add_studio_parser
    add_studio_parser(subparsers)

    return parser


def main():
    # Started by Apollo: list the files this command writes, for its job page.
    from tools.lib.outputs import install as record_outputs
    record_outputs()
    args = build_parser().parse_args()

    # Resolve positional/--id: explicit --id wins, then positional id_pos,
    # then a per-command default so handlers always receive a string id.
    if hasattr(args, "id"):
        if not args.id:
            args.id = f"{args.domain}_{getattr(args, 'test_cmd', None) or getattr(args, 'validate_cmd', None) or getattr(args, 'manifest_cmd', None) or args.domain}"

    # Dispatch to domain handlers
    if args.domain in ("hardware", "provider", "pipeline", "asset", "benchmark", "upgrade"):
        from tools.core.cli import handle as handle_core
        return handle_core(args)
    if args.domain == "studio":
        from tools.studio import handle_studio
        return handle_studio(args)
    elif args.domain == "validate":
        from tools.validate import handle_validate
        return handle_validate(args)
    elif args.domain == "manifest":
        from tools.manifest import handle_manifest
        return handle_manifest(args)
    elif args.domain == "test":
        from tools.test import handle_test
        return handle_test(args)

    return 0


if __name__ == "__main__":
    sys.exit(main())