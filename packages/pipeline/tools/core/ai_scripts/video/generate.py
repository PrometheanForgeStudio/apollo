"""Wan 2.1 video: generate.py <snapshot> <out.mp4> <prompt> <width> <height> <frames> <steps> <seed>
[<video to draw again> <strength>].

The text encoder (about 11 GB) is loaded, used and freed before the video model is loaded, so that
a 16 GB machine never holds both.
"""

import gc
import sys

import torch
from diffusers import AutoencoderKLWan, WanPipeline, WanVideoToVideoPipeline
from diffusers.schedulers import UniPCMultistepScheduler
from diffusers.utils import export_to_video, load_video
from transformers import AutoTokenizer, UMT5EncoderModel

snapshot, out, prompt = sys.argv[1:4]
width, height, frames, steps, seed = map(int, sys.argv[4:9])
source, strength = (sys.argv[9], float(sys.argv[10])) if len(sys.argv) > 9 else (None, None)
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


tokenizer = AutoTokenizer.from_pretrained(snapshot, subfolder="tokenizer")
encoder = UMT5EncoderModel.from_pretrained(snapshot, subfolder="text_encoder", dtype=torch.bfloat16)
asked, unwanted = encode(tokenizer, encoder, prompt), encode(tokenizer, encoder, "")
del encoder
gc.collect()

vae = AutoencoderKLWan.from_pretrained(snapshot, subfolder="vae", torch_dtype=torch.float32)
pipe = (WanVideoToVideoPipeline if source else WanPipeline).from_pretrained(snapshot, vae=vae, text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16)
pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=3.0)
pipe.to(device)
pipe.vae.enable_tiling()
asking = dict(prompt_embeds=asked, negative_prompt_embeds=unwanted, width=width // 16 * 16,
              height=height // 16 * 16, num_inference_steps=steps, guidance_scale=5.0,
              generator=torch.Generator("cpu").manual_seed(seed))
if source:
    # at most `frames` of the video, at the model's size, and 4n+1 of them
    seen = load_video(source)[:frames]
    seen = [picture.resize((asking["width"], asking["height"])) for picture in seen[:(len(seen) - 1) // 4 * 4 + 1]]
    made = pipe(video=seen, strength=strength, **asking).frames[0]
else:
    made = pipe(num_frames=(frames - 1) // 4 * 4 + 1, **asking).frames[0]
export_to_video(made, out, fps=16)
