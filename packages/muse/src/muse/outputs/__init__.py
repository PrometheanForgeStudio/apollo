"""Look at a version and take it elsewhere: renders, checks and converted files.

The scripts in tools/kiln/ are blender-kiln's (MIT). Nothing here changes a version: renders and
reports go to <asset>/reviews/<version>/, converted files to <asset>/outputs/<version>/.
"""

from muse.outputs.blender import KILN, TIMEOUT, inspect_file, run_script, to_glb, to_png
from muse.outputs.bundle import USES, bundle
from muse.outputs.checks import CHECKS, VIEWS, check
from muse.outputs.convert import FORMATS, NAMES, convert
from muse.outputs.source import look_at_reference, model_of, reference_of, set_reference

__all__ = ["CHECKS", "FORMATS", "KILN", "NAMES", "TIMEOUT", "USES", "VIEWS", "bundle", "check", "convert",
           "inspect_file", "look_at_reference", "model_of", "reference_of", "run_script", "set_reference", "to_glb",
           "to_png"]
