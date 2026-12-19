# 0006 Providers as processes; MCP for agents

Status: Accepted, 2026-12-18

## Context
Model stacks have conflicting dependencies (torch versions, CUDA, MLX). MCP servers exist for
Blender, AssetFurnace, Meshy, Unreal.

## Decision
Heavy providers run as child processes in their own environments (AssetFurnace's venv, Blender, Godot,
ACE-Step's venv) or behind localhost HTTP (trellis.cpp server, ComfyUI). The pipeline engine talks to
them through provider adapters. MCP servers are loaded by the agent programs (Claude Code etc.) for
interactive work; they are not the engine's transport.

## Consequences
Isolation (a broken install cannot crash the studio), cross-environment coexistence, uniform
cancel/timeout via process trees. Startup cost per stage (model load) is accepted for now; long-lived
HTTP workers can remove it later.
