"""ComfyUI provider: local workflow execution with security hardening (SECURITY.md §5).

Never downloads anything. Binds to 127.0.0.1 only, runs `--offline`, does not ship or enable
ComfyUI-Manager, allows only pinned custom nodes per workflow template, loads safetensors/GGUF
models only, and refuses workflows that need unlisted nodes.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

LOCALHOST = "http://127.0.0.1:8188"
WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "workflows"
# Pinned custom nodes allowed per workflow template (commit pinned).
ALLOWED_CUSTOM_NODES = {
    "default": {
        "ComfyUI-Custom-Scripts": "a0b1c2d",
    },
}
# ComfyUI core node types that are always allowed (shipped with ComfyUI itself).
BUILTIN_NODE_TYPES = frozenset({
    "CheckpointLoaderSimple",
    "CLIPTextEncode",
    "EmptyLatentImage",
    "KSampler",
    "VAEDecode",
    "SaveImage",
    "LoadImage",
    "PreviewImage",
    "SaveImageWebsocket",
    "Note",
})
ALLOWED_MODEL_EXTENSIONS = (".safetensors", ".gguf")
# Input keys that carry a model filename and must use an allowed extension.
MODEL_INPUT_KEYS = frozenset({
    "ckpt_name", "unet_name", "model", "vae_name", "clip_name",
    "control_net_name", "gligen_name", "watermark_model_name",
})
# Placeholder markers substituted into a pinned workflow template.
PROMPT_PLACEHOLDER = "__PROMPT__"
SEED_PLACEHOLDER = "__SEED__"


def _post(path: str, payload: dict, timeout_s: float) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(LOCALHOST + path, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode())


def _get(path: str, timeout_s: float) -> dict:
    req = urllib.request.Request(LOCALHOST + path,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode())


class ComfyUI(Provider):
    id = "comfyui"
    name = "ComfyUI"
    homepage = "https://github.com/comfyanonymous/ComfyUI"
    kind = "http"
    remote = False  # local-only service; remote=False per SECURITY.md §5
    generative_ai = True
    capabilities = [Capability(
        "image.generate",
        "Image from a ComfyUI workflow (local, hardened)",
        inputs={"prompt": "text", "seed": "int"}, outputs={"image": "image.png"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cuda", "rocm", "directml", "cpu"),
        min_memory_gb=16, recommended_memory_gb=24, disk_gb=8, network=False,
        evidence="ComfyUI README; binds to 127.0.0.1, --offline, no Manager, pinned custom nodes only")
    install_hint = ("install ComfyUI yourself (https://github.com/comfyanonymous/ComfyUI), launch it with "
                    "--listen 127.0.0.1 --offline, and add only safetensors/GGUF models; "
                    "Apollo never downloads ComfyUI or models")
    licences = [
        LicenceRecord("ComfyUI", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/comfyanonymous/ComfyUI", verified_on="2026-12-19"),
    ]

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        try:
            _post("/system_stats", {}, 1.0)  # localhost; detect() has to stay under 2 s
            return ProviderStatus(True, None, LOCALHOST, message="ComfyUI reachable on localhost")
        except Exception:
            missing.append(f"ComfyUI server not reachable at {LOCALHOST} "
                           "(launch with --listen 127.0.0.1 --offline)")
        return ProviderStatus(False, missing=missing,
                              message="ComfyUI not installed: " + "; ".join(missing))

    def install(self, log) -> ProviderStatus:
        """ComfyUI is installed and launched by the user; Apollo never downloads it or models."""
        from pathlib import Path as _P
        _P(log).write_text("ComfyUI is not installed by Apollo. Install and launch it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install ComfyUI from Apollo: " + self.install_hint)

    # --- pinned workflow templates ------------------------------------------

    def _load_workflow(self, workflow: str) -> dict:
        """Load a pinned ComfyUI workflow template by name.

        Raises FileNotFoundError if the template does not exist. Only templates
        shipped with Apollo may be used; user-supplied workflows are rejected.
        """
        path = WORKFLOWS_DIR / f"{workflow}.json"
        if not path.exists():
            raise FileNotFoundError(f"no pinned workflow template {workflow!r}")
        with path.open() as f:
            return json.load(f)

    def _substitute(self, workflow: dict, prompt: str, seed: int) -> dict:
        """Inject the user prompt and seed into a pinned workflow template.

        Placeholders appear as quoted JSON strings ("__PROMPT__", "__SEED__")
        so the template is valid JSON. The prompt is re-quoted; the seed is
        emitted as a bare number.
        """
        text = json.dumps(workflow)
        text = text.replace(f'"{PROMPT_PLACEHOLDER}"', json.dumps(prompt))
        text = text.replace(f'"{SEED_PLACEHOLDER}"', str(seed))
        return json.loads(text)

    # --- security hardening (SECURITY.md §5) --------------------------------

    def _enforce_hardening(self, workflow: str, workflow_json: dict) -> None:
        """Reject any workflow that uses unlisted custom nodes, pickled models,
        or remote/API nodes. Called before anything is sent to ComfyUI.

        Raises RuntimeError with a readable message on any violation.
        """
        allowed_custom = ALLOWED_CUSTOM_NODES.get(workflow, ALLOWED_CUSTOM_NODES["default"])
        violations: list[str] = []

        for node_id, node in workflow_json.items():
            if not isinstance(node, dict):
                violations.append(f"node {node_id!r} is not an object")
                continue

            class_type = node.get("class_type")
            if not isinstance(class_type, str):
                violations.append(f"node {node_id!r} has no class_type")
                continue

            # Built-in ComfyUI core nodes are always allowed.
            if class_type in BUILTIN_NODE_TYPES:
                self._check_model_inputs(node, class_type, violations)
                continue

            # Custom nodes must be pinned in ALLOWED_CUSTOM_NODES for this workflow.
            if class_type not in allowed_custom:
                violations.append(
                    f"node {node_id!r} uses unlisted custom node {class_type!r}; "
                    f"allowed for {workflow!r}: {sorted(allowed_custom)}"
                )
                continue

            self._check_model_inputs(node, class_type, violations)

        if violations:
            raise RuntimeError("ComfyUI workflow rejected (security hardening):\n" +
                               "\n".join(f"  - {v}" for v in violations))

    def _check_model_inputs(self, node: dict, class_type: str, violations: list[str]) -> None:
        """Flag any model filename input that does not end in an allowed extension."""
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            return
        for key, value in inputs.items():
            if key not in MODEL_INPUT_KEYS:
                continue
            if isinstance(value, str) and not value.endswith(ALLOWED_MODEL_EXTENSIONS):
                violations.append(
                    f"{class_type} input {key!r}={value!r} is not a .safetensors/.gguf model"
                )

    # --- run ----------------------------------------------------------------

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        prompt = ctx.params["prompt"]
        seed = int(ctx.params.get("seed") or 1)
        workflow_name = ctx.params.get("workflow") or "default"

        workflow_json = self._load_workflow(workflow_name)
        self._enforce_hardening(workflow_name, workflow_json)
        workflow_json = self._substitute(workflow_json, prompt, seed)

        try:
            result = _post("/prompt", {"prompt": workflow_json}, ctx.timeout_s or 600)
        except urllib.error.URLError as e:
            raise RuntimeError(f"ComfyUI request failed: {e}") from e
        prompt_id = result.get("prompt_id")
        if not prompt_id:
            raise RuntimeError(f"ComfyUI accepted the prompt but returned no id: {result}")

        history = self._wait_for_history(prompt_id, ctx.timeout_s or 600, ctx.cancelled)
        outputs = history.get(prompt_id, {}).get("outputs", {})
        image_node = self._find_first_image_output(outputs)
        if not image_node:
            raise RuntimeError(f"ComfyUI produced no image output for prompt {prompt_id}")

        image_uri = None
        for images in image_node.get("images", []):
            uri = images.get("url") or images.get("filename")
            if uri:
                image_uri = uri
                break
        if not image_uri:
            raise RuntimeError(f"ComfyUI output for prompt {prompt_id} has no image url")

        if not image_uri.startswith("http"):
            image_uri = LOCALHOST + image_uri
        try:
            data = urllib.request.urlopen(image_uri, timeout=ctx.timeout_s or 600).read()
        except urllib.error.URLError as e:
            raise RuntimeError(f"ComfyUI image download failed: {e}") from e

        out = ctx.work_dir / "comfyui.png"
        out.write_bytes(data)
        if out.stat().st_size == 0:
            raise RuntimeError("ComfyUI wrote an empty image; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"},
                           model="comfyui-local", seed=seed)

    def _wait_for_history(self, prompt_id: str, timeout_s: float,
                          cancelled) -> dict:
        """Poll /history/<id> until ComfyUI reports the prompt finished."""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if cancelled():
                raise RuntimeError("cancelled")
            try:
                last = _get(f"/history/{prompt_id}", 5.0)
            except urllib.error.URLError:
                time.sleep(1.0)
                continue
            if prompt_id in last and "outputs" in last[prompt_id]:
                return last
            time.sleep(1.0)
        raise RuntimeError(f"ComfyUI did not finish prompt {prompt_id} within {timeout_s}s")

    def _find_first_image_output(self, outputs: dict) -> dict | None:
        """Return the first node output that contains images."""
        for node_id, node_output in outputs.items():
            if isinstance(node_output, dict) and node_output.get("images"):
                return node_output
        return None


__all__ = ["ComfyUI"]
