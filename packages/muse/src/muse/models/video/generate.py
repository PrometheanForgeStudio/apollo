"""Wan 2.1 VACE: generate.py <args.json>.

`{"model": snapshot, "out": folder, "prompt", "width", "height", "frames", "steps", "seed", "control":
folder of pictures, "mask": folder of black and white pictures (white is drawn anew), "reference":
picture, "hold": how closely the control is followed}`. Writes the frames as numbered PNGs.

The text encoder (about 11 GB) is loaded, used and freed before the video model is loaded, so that
a 16 GB machine never holds both.
"""

import gc
import json
import sys
from pathlib import Path

import numpy as np
import torch
from diffusers import AutoencoderKLWan, WanVACEPipeline
from diffusers.schedulers import UniPCMultistepScheduler
from PIL import Image
from transformers import AutoTokenizer, UMT5EncoderModel

a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
snapshot = a["model"]
device = "mps" if torch.backends.mps.is_available() else "cuda"
LENGTH = 512


def encode(tokenizer, encoder, text):
    given = tokenizer([" ".join(text.split())], padding="max_length", max_length=LENGTH, truncation=True,
                      add_special_tokens=True, return_attention_mask=True, return_tensors="pt")
    with torch.no_grad():
        hidden = encoder(given.input_ids, given.attention_mask).last_hidden_state
    used = int(given.attention_mask.sum())
    hidden[:, used:] = 0  # the model was trained with zeros after the words
    return hidden.to(device)


def pictures(folder, size, mode):
    return [Image.open(f).convert(mode).resize(size) for f in sorted(Path(folder).glob("*.png"))]


tokenizer = AutoTokenizer.from_pretrained(snapshot, subfolder="tokenizer")
encoder = UMT5EncoderModel.from_pretrained(snapshot, subfolder="text_encoder", dtype=torch.bfloat16)
asked, unwanted = encode(tokenizer, encoder, a["prompt"]), encode(tokenizer, encoder, "")
del encoder
gc.collect()

vae = AutoencoderKLWan.from_pretrained(snapshot, subfolder="vae", torch_dtype=torch.float32)
pipe = WanVACEPipeline.from_pretrained(snapshot, vae=vae, text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16)
pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=3.0)
pipe.to(device)
pipe.vae.enable_tiling()
size = (a["width"] // 16 * 16, a["height"] // 16 * 16)
asking = dict(prompt_embeds=asked, negative_prompt_embeds=unwanted, width=size[0], height=size[1],
              num_frames=a["frames"], num_inference_steps=a["steps"], guidance_scale=5.0,
              generator=torch.Generator("cpu").manual_seed(a["seed"]))
if a.get("control"):
    asking.update(video=pictures(a["control"], size, "RGB"), mask=pictures(a["mask"], size, "L"),
                  conditioning_scale=a.get("hold", 1.0))
if a.get("reference"):
    asking["reference_images"] = [Image.open(a["reference"]).convert("RGB")]
for number, frame in enumerate(pipe(**asking).frames[0], 1):
    Image.fromarray((np.clip(frame, 0, 1) * 255).round().astype(np.uint8)).save(Path(a["out"]) / f"{number:05d}.png")
