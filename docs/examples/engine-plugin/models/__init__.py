"""A model: a provider, and its row on the Downloads tab. This one copies a picture, so that it
needs nothing installed."""

import shutil

from hephaestus.components.model import Component
from hephaestus.providers.contract import (
    Capability,
    Provider,
    ProviderStatus,
    Requirements,
    StageOutput,
)


class Mirror(Provider):
    id = "words-mirror"
    name = "Mirror (example)"
    kind = "local-process"
    homepage = "https://example.com/mirror"
    capabilities = [
        Capability("image.upscale", "Copy a picture", inputs={"image": "image.png"},
                   outputs={"image": "image.png"})
    ]
    requirements = Requirements(evidence="copies a file")
    licences = []

    def detect(self):
        return ProviderStatus(True, version="1.0")

    def run(self, ctx):
        out = ctx.work_dir / "mirrored.png"
        shutil.copyfile(ctx.inputs["image"], out)
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="mirror")


PROVIDERS = (Mirror,)
ROWS = (
    (9000, lambda: Component("words-mirror", "Mirror (example)", "model", "an example", "MIT",
                             "https://example.com/mirror", installed=True)),
)
