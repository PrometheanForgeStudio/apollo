# Security and trust boundaries

Apollo runs programs on the user's machine on the user's behalf. Assume every downloaded model,
custom node, plugin, third-party script and agent-written file may be hostile.

## 1. Boundaries

| Boundary | Control | Status |
|---|---|---|
| Browser → server | `proxy.ts`: answers only on localhost hosts (DNS-rebinding defence), rejects cross-origin requests (Origin, `Sec-Fetch-Site`), remote access only with `STUDIO_TOKEN` (≥ 24 chars) + `STUDIO_HOSTS`, constant-time cookie check | built |
| Server → commands | the browser sends a command *path* + form values; argv is built from the CLI schema (`lib/argv.ts`); `studio` commands cannot run as jobs; no shell strings | built |
| Server → files | `resolveReadable` confines reads to configured roots, rejects `..`, absolute paths and NUL | built |
| Core → providers | argv lists only (`tools.core.procs`), never `shell=True`; each run writes in its own stage folder | in progress |
| Blender | `--factory-startup` (no user add-ons or startup scripts), `-b` headless, only Apollo's scripts | in progress |
| Plugins | never auto-discovered; only `module:Class` entries in `APOLLO_PLUGINS` are imported | in progress |
| Remote providers | `remote=True` providers never run without per-run opt-in; UI shows what is uploaded and what it costs | designed |
| Agents | run with the user's permissions, in their own permission modes; Claude Code's permission prompts are routed to the Studio | built |

## 2. Credentials

- API keys come from environment variables or the OS keychain (macOS Keychain, Windows Credential
  Manager, libsecret), never from manifests, logs, `version.json` or job records.
- `.env*` files are gitignored. Logs are written by tools; providers must not echo secrets.
- Manifests record *that* a remote service was used (provider, endpoint, time, what was sent),
  never the credential.

## 3. Untrusted inputs

- **Imported files** are copied into the stage folder and parsed by bounded readers (the GLB reader
  checks every accessor against buffer bounds). Files go to Blender/Godot only inside the user's
  own machine, the same trust level as opening them by hand.
- **Archives** (future: asset packs): extract with member-path checks (no absolute paths, no `..`,
  no symlinks escaping the target), size and file-count limits.
- **Model weights**: prefer `safetensors`/GGUF; refuse pickle (`.ckpt`, `.pt`, `.bin` pickles) unless
  the user approves that specific file. Record the sha256 of weights a provider used when known.

## 4. Downloads and installs

- No provider downloads anything from `detect()` or `run()`.
- Installs are shown as instructions, with size, licence and source; the user runs them or
  approves them explicitly. Upstream install scripts (`install.sh`, `install.ps1`) are read
  before they are recommended.

## 5. ComfyUI hardening (when the ComfyUI provider lands)

From the 2D research (`docs/RESEARCH/candidates-2d.md`): ComfyUI-Manager was abused in 2026 to
install malicious custom nodes (CVE-2025-67303). Apollo will:
- bind ComfyUI to `127.0.0.1`, run with `--offline` where supported;
- not ship or enable ComfyUI-Manager;
- keep an allow-list of custom nodes (pinned commits) per workflow template, and refuse workflows
  that need others;
- load only safetensors/GGUF models;
- keep API/paid nodes disabled unless a remote opt-in exists for that run.

## 6. Licence safety (legal, not security, but enforced the same way)

- `tools/lib/licences.py` deny-list (MusicGen, AudioGen, AudioLDM2, FLUX.1-dev, FLUX.2 klein 9B,
  Qwen-Image-2.1, Hunyuan*, SDXL Turbo…) is checked by providers that take a model name.
- **rembg's default model is BRIA RMBG (non-commercial)**: any background-removal provider must pass
  an explicit model (BiRefNet) and the deny-list gains `rmbg`/`bria`.
- Providers whose licence records are `non-commercial` or `territory-restricted` are `unsupported`
  and cannot be selected.

## 7. Resource exhaustion

- Heavy jobs queue one at a time per machine (existing heavy lane).
- Providers declare memory minimums; the registry refuses `other-machine` providers before running.
- Stage timeouts exist for checks; generation stages may run without a limit (a 9-minute Pixal3D
  run is normal on an M1) but are always cancellable, and cancel kills the process tree.
- Disk: free space is shown in the hardware panel; providers declare `disk_gb` where known.

## 8. Reporting

Security issues: open a private report to the repository owner; do not file public issues with
exploit details.
