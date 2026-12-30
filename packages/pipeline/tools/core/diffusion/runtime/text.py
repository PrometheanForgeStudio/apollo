"""Text to conditioning."""

from __future__ import annotations

import torch

import apollo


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
            with torch.inference_mode():
                made = encoder(torch.tensor([ids], device=encoder.device), output_hidden_states=True)
                if skip == 1:
                    chunks.append(made.last_hidden_state)
                else:
                    if skip > len(made.hidden_states):
                        raise ValueError(f"this text encoder has {len(made.hidden_states)} layers to stop at")
                    norm = getattr(encoder, "text_model", encoder).final_layer_norm
                    chunks.append(norm(made.hidden_states[-skip]))
        return ({"embeds": torch.cat(chunks, dim=1)},)


class ConditioningZeroOut(apollo.Node):
    def run(self, conditioning: dict):
        return ({"embeds": torch.zeros_like(conditioning["embeds"])},)
