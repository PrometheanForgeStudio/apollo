"""Text to conditioning.

A conditioning is `{"parts": [...]}`: each part has `embeds`, and, when it covers only some of the
picture, `area` (height, width, top, left, in latent cells) and `strength`.
"""

from __future__ import annotations

import torch

import apollo

from .lora import TEXT, applied


class CLIPSetLastLayer(apollo.Node):
    def run(self, clip: dict, stop_at_clip_layer: int):
        return ({**clip, "skip": -stop_at_clip_layer},)


class CLIPTextEncode(apollo.Node):
    def run(self, clip: dict, text: str):
        tokenizer, encoder, skip = clip["tokenizer"], clip["encoder"], clip["skip"]
        words = tokenizer(text, add_special_tokens=False, truncation=False, verbose=False).input_ids
        room = tokenizer.model_max_length - 2
        chunks = []
        # A long prompt is encoded in pieces, one after another, so that none of it is cut off.
        for start in range(0, max(len(words), 1), room):
            ids = [tokenizer.bos_token_id, *words[start:start + room], tokenizer.eos_token_id]
            ids += [tokenizer.pad_token_id] * (tokenizer.model_max_length - len(ids))
            with torch.inference_mode(), applied(encoder, TEXT, clip.get("loras", [])):
                made = encoder(torch.tensor([ids], device=encoder.device), output_hidden_states=True)
                if skip == 1:
                    chunks.append(made.last_hidden_state)
                else:
                    if skip > len(made.hidden_states):
                        raise ValueError(f"this text encoder has {len(made.hidden_states)} layers to stop at")
                    norm = getattr(encoder, "text_model", encoder).final_layer_norm
                    chunks.append(norm(made.hidden_states[-skip]))
        return ({"parts": [{"embeds": torch.cat(chunks, dim=1)}]},)


class ConditioningZeroOut(apollo.Node):
    def run(self, conditioning: dict):
        return ({"parts": [{**p, "embeds": torch.zeros_like(p["embeds"])} for p in conditioning["parts"]]},)


class ConditioningCombine(apollo.Node):
    def run(self, conditioning_1: dict, conditioning_2: dict):
        return ({"parts": conditioning_1["parts"] + conditioning_2["parts"]},)


class ConditioningSetArea(apollo.Node):
    def run(self, conditioning: dict, width: int, height: int, x: int, y: int, strength: float):
        area = (height // 8, width // 8, y // 8, x // 8)
        return ({"parts": [{**p, "area": area, "strength": strength} for p in conditioning["parts"]]},)
