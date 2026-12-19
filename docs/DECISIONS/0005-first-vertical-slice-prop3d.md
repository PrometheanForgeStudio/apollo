# 0005 First vertical slice: prop-3d for Godot

Status: Accepted, 2026-12-18

## Context
Candidates: AssetFurnace image-to-3D, procedural 3D (Kiln/Greenware or Blender), ComfyUI image workflow.

## Decision
`prop-3d`: pluggable source (Blender procedural recipe, AssetFurnace Pixal3D from an image, or import)
→ inspect → Blender processing → validation → Godot headless import check → package.

## Why
- Every required tool is installed and verified here (Blender 5.3, Godot 4.7.2, Pixal3D run recorded at 511 s).
- The procedural and import sources run on every OS on CPU (ADR 0002), so the slice is real on any machine.
- It exercises all six core systems; the AI source is just another provider.
- ComfyUI is not installed (would need a large download and approval). Greenware/Kiln are agent-facing
  procedural tools; Blender scripts give deterministic, testable stages today, and Greenware can be added as a provider.

## Consequences
The first real AI generation path is Pixal3D on Apple Silicon/NVIDIA/AMD via AssetFurnace; trellis.cpp follows (roadmap D2).
