"""The provider contract and registry. See docs/INTEGRATION_CONTRACT.md.

A provider is anything that can do a capability: a generator (Pixal3D), a
processor (Blender), a checker (Godot's importer), a remote service. The core never names one;
pipelines ask the registry for a capability and the user (or the pipeline's default) picks.

The contract is in `contract`, what the registry says about running one here in `assessment`, and
the list of built-in providers in `registry`. Import all of them from here.
"""

from tools.core.providers.assessment import (EXTERNAL, NOT_INSTALLED, OTHER_MACHINE, REDUCED, SUITABLE, UNSUPPORTED,
                                             Assessment, approval_needed, assess)
from tools.core.providers.contract import (KINDS, Capability, Provider, ProviderStatus, Requirements, StageContext,
                                           StageOutput)
from tools.core.providers.registry import Registry, default_registry

__all__ = ["EXTERNAL", "KINDS", "NOT_INSTALLED", "OTHER_MACHINE", "REDUCED", "SUITABLE", "UNSUPPORTED", "Assessment",
           "Capability", "Provider", "ProviderStatus", "Registry", "Requirements", "StageContext", "StageOutput",
           "approval_needed", "assess", "default_registry"]
