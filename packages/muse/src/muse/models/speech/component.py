"""The speech models on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.speech import install as speech_setup


def speech() -> Component:
    left = speech_setup.missing()
    here = not left
    return Component("speech", "Speech (Kokoro, Chatterbox, Whisper, Demucs)", "model",
                     "says text, copies a voice (with sounds such as [laugh], [sigh] or [cough]), writes down "
                     "speech and takes songs apart (Apple Silicon)",
                     "Apache-2.0 and MIT; Demucs' training data not verified; espeak-ng is GPL-3.0",
                     "https://huggingface.co/hexgrad/Kokoro-82M", speech_setup.DOWNLOAD_GB, here,
                     str(speech_setup.folder()), used(speech_setup.folder()) if here else None, ["uv"], ", ".join(left),
                     installable=speech_setup.supported() and not here,
                     hint="Some models are in the Hugging Face cache, which other programs share: remove them there."
                     if speech_setup.supported() else "Apple Silicon only.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((820, speech),)
RECIPES = {"speech": Recipe(setup_module("speech_setup"))}
