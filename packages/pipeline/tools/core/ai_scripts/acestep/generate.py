"""Run by ACE-Step's own Python: one piece of music to one WAV file.

    <ace-step>/.venv/bin/python generate.py <ace-step dir> <request.json> <out.wav>

Never downloads: the caller checks the weights are there, and the downloader is closed off here.
"""

import json
import shutil
import sys
from pathlib import Path


def _refuse(*args, **kwargs):
    raise RuntimeError("weights are missing; install ACE-Step on the Models and dependencies page")


def main() -> None:
    root, request, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), Path(sys.argv[3])
    sys.path.insert(0, str(root))
    from acestep import model_downloader

    model_downloader.download_main_model = model_downloader.download_submodel = _refuse

    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler

    dit = AceStepHandler()
    message, ok = dit.initialize_service(project_root=str(root), config_path="acestep-v15-turbo", device="auto")
    if not ok:
        raise SystemExit(f"ACE-Step could not load its model: {message}")
    llm = LLMHandler()      # stays unloaded unless the song is planned first
    if request["planning"]:
        backend = "mlx" if sys.platform == "darwin" else "vllm"
        message, ok = llm.initialize(checkpoint_dir=str(root / "checkpoints"), lm_model_path="acestep-5Hz-lm-1.7B",
                                     backend=backend, device="auto")
        if not ok:
            raise SystemExit(f"ACE-Step could not load its planner: {message}")

    lyrics = request.get("lyrics") or ""
    params = GenerationParams(
        task_type="text2music", caption=request["prompt"], lyrics=lyrics or "[Instrumental]",
        instrumental=not lyrics, bpm=request.get("bpm"), keyscale=request.get("key") or "",
        duration=request["duration"], seed=request["seed"], inference_steps=8, guidance_scale=1.0,
        thinking=request["planning"], use_cot_metas=request["planning"], use_cot_caption=request["planning"],
        use_cot_lyrics=False)
    config = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[request["seed"]], audio_format="wav")
    result = generate_music(dit, llm, params=params, config=config, save_dir=str(out.parent / "raw"))
    if not result.success or not result.audios:
        raise SystemExit(f"ACE-Step failed: {result.error or result.status_message}")
    shutil.move(result.audios[0]["path"], out)
    shutil.rmtree(out.parent / "raw", ignore_errors=True)


if __name__ == "__main__":
    main()
