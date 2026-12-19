# 0002 Windows, Linux and macOS on any hardware

Status: Accepted, 2026-12-18 (owner's instruction during the session)

## Context
The original brief named an M1 16 GB Mac as the development machine. The owner then required that
the studio support any hardware and Windows, Linux and macOS.

## Decision
- The core is OS-neutral (pathlib, argv lists, stdlib) and has Windows code paths for processes,
  memory and GPU probing.
- Providers declare `os` and `accelerators` (cuda, rocm, metal, directml, vulkan, cpu) and memory
  minimums with evidence. The registry reports what runs here, what needs another machine, and what
  is remote.
- Each modality must have at least one CPU-capable path, even if slower or lower quality
  (e.g. procedural 3D, stable-diffusion.cpp on CPU, ffmpeg audio processing).
- Prefer cross-backend runtimes (GGML/llama.cpp-family such as trellis.cpp, stable-diffusion.cpp;
  ncnn-vulkan) over CUDA-only Python stacks.

## Consequences
- The existing `/bin/sh` job launcher must be replaced (roadmap B6).
- Windows verification needs a Windows machine; until then Windows paths are "implemented, unverified".
