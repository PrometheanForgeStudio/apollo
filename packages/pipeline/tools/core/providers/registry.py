"""The providers there are: the built-in ones and those plugins add."""

from __future__ import annotations

from tools.core.providers.contract import KINDS, Provider


class Registry:
    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}

    def register(self, provider: Provider) -> None:
        if provider.kind not in KINDS:
            raise ValueError(f"{provider.id}: unknown kind {provider.kind}")
        if provider.id in self._providers:
            raise ValueError(f"provider {provider.id} registered twice")
        self._providers[provider.id] = provider

    # Ids that saved plans may still name, and what replaced them.
    RENAMED = {"assetfurnace-pixal3d": "pixal3d"}

    def get(self, provider_id: str) -> Provider:
        provider_id = self.RENAMED.get(provider_id, provider_id)
        try:
            return self._providers[provider_id]
        except KeyError:
            raise KeyError(f"no provider {provider_id!r}; known: {', '.join(sorted(self._providers))}") from None

    def all(self) -> list[Provider]:
        return list(self._providers.values())

    def for_capability(self, cap_id: str) -> list[Provider]:
        return [p for p in self._providers.values() if p.capability(cap_id)]


def default_registry() -> Registry:
    """Every built-in provider. Third-party providers: see docs/PLUGIN_SDK.md."""
    from tools.core.providers.addon import AddOn
    from tools.core.providers.agent import Agent
    from tools.core.providers.document import DocumentReader
    from tools.core.providers.hero import HeadCrop, HeadGraft, Upscale
    from tools.core.providers.mesh_tools import BlenderMeshTools
    from tools.core.providers.parts import DrawPart, PlaceParts
    from tools.core.providers.camera_views import CameraViews
    from tools.core.providers.pixelize import Pixelize
    from tools.core.providers.sprite import SpriteProcess
    from tools.core.providers.direct3d import Direct3DV3
    from tools.core.providers.direct3d_inputs import Direct3DNormals, VecShape
    from tools.core.providers.hunyuan import Hunyuan3D
    from tools.core.providers.qwen_image import QwenImage, QwenViews
    from tools.core.providers.sf3d import StableFast3D
    from tools.core.providers.pixal3d import Pixal3D
    from tools.core.providers.blender import (BlenderWired, BlenderLods, BlenderProcessor, BlenderProps, BlenderProcedural,
                                              BlenderBuild, BlenderRepaint, BlenderScript,
                                              BlenderThumbnail, BlenderViews,
                                              BlenderSpriteFrames)
    from tools.core.providers.comfyui import ComfyUI
    from tools.core.providers.seam import LamaSeam
    from tools.core.providers.track import SamTrack
    from tools.core.providers.faces import FaceRestore, MuseTalk
    from tools.core.providers.video import FfmpegVideo, WanVideo
    from tools.core.providers.gltfpack import Gltfpack
    from tools.core.providers.godot import GodotImport
    from tools.core.providers.importer import FileImport
    from tools.core.providers.inspect import GltfInspector
    from tools.core.providers.kiln_rig import KilnGaits, KilnMotions, SkinTokensRig, UniMate
    from tools.core.providers.meshy import Meshy
    from tools.core.providers.spot_fix import SpotFix
    from tools.core.providers.pixel_match import PixelMatch
    from tools.core.providers.textart import Kiln3D, Pagan, Segan
    from tools.core.providers.trellis import Trellis
    from tools.core.providers.huggingface import HfFlux, HfTrellis
    from tools.core.providers.twod import TwoD
    from tools.core.providers.mflux import MfluxFlux2
    from tools.core.providers.back_view import BackView
    from tools.core.providers.birefnet import BirefNet
    from tools.core.providers.rigify import BlenderRigify
    from tools.core.providers.ace_step import AceStep, AceStepRepaint
    from tools.core.providers.ffmpeg_audio import FfmpegAudio
    from tools.core.providers.sfx_synth import ProceduralSfx
    from tools.core.providers.moss_sfx import MossSoundEffect
    from tools.core.providers.speech import ChatterboxClone, DemucsStems, KokoroSpeech, WhisperTranscribe
    from tools.core.providers.vision import MediaPipePose, Metric3dDepth
    from tools.core.providers.sam_parts import SamParts
    from tools.core.providers.seedvc import SeedVcVoice
    from tools.core.providers.kimodo import KimodoMotion
    from tools.core.providers.layers import LayerDLayers
    from tools.core.providers.marigold import MarigoldMaterial
    from tools.core.providers.node_worker import NodeWorker
    from tools.core.providers.diffusion import Diffusers
    from tools.core.providers.unreal import UnrealImport
    from tools.core.providers.unity import UnityImport
    from tools.core.plugins import load_plugins

    reg = Registry()
    providers = [FileImport(), BlenderProcedural(), Pixal3D(), Direct3DV3(), VecShape(), Direct3DNormals(), Hunyuan3D(), StableFast3D(), QwenImage(), QwenViews(), AddOn(), Agent(), BlenderThumbnail(), BlenderProcessor(),
                 GltfInspector(), GodotImport(), Kiln3D(), Pagan(), Segan(), MfluxFlux2(), BirefNet(),
                 BlenderRigify(), Trellis(), TwoD(), AceStep(), FfmpegAudio(), ProceduralSfx(), MossSoundEffect(),
                 KokoroSpeech(), ChatterboxClone(), WhisperTranscribe(), DemucsStems(),
                 Metric3dDepth(), MediaPipePose(), MarigoldMaterial(), CameraViews(), LayerDLayers(), KimodoMotion(), SeedVcVoice(), AceStepRepaint(), SamParts(), FfmpegVideo(), WanVideo(), LamaSeam(), SamTrack(), FaceRestore(), MuseTalk(), BlenderWired(),
                 HfFlux(), HfTrellis(),
                 UnrealImport(), UnityImport(), ComfyUI(), BlenderLods(), BlenderProps(), SkinTokensRig(), KilnMotions(), KilnGaits(), UniMate(), HeadCrop(), HeadGraft(), Upscale(), BlenderMeshTools(), SpriteProcess(), Pixelize(), DrawPart(), PlaceParts(), PixelMatch(), BackView(), SpotFix(), BlenderRepaint(), Gltfpack(), Meshy(), BlenderScript(),
                 BlenderBuild(), NodeWorker(), Diffusers(),
                 DocumentReader(), BlenderViews(), BlenderSpriteFrames()]
    for p in providers:
        reg.register(p)
    load_plugins(reg)
    return reg
