"""Whether a USDZ suits AR Quick Look, by USD's own ARKit checker (blender-kiln's, MIT).

    blender -b --factory-startup --python check_usdz.py -- file.usdz
"""

import sys

try:
    from pxr import UsdUtils
    UsdUtils.ComplianceChecker    # gone from the USD that Blender 5.3 carries
except (ImportError, AttributeError):
    print("ARKIT unknown")
else:
    checker = UsdUtils.ComplianceChecker(arkit=True, skipARKitRootLayerCheck=False, rootPackageOnly=False,
                                         skipVariants=False, verbose=False)
    try:
        from pxr import Sdr
        known = Sdr.Registry().GetShaderNodeByIdentifier("UsdPreviewSurface") is not None
    except Exception:    # usd-core's wheels carry no shader definitions, and asking raises
        known = False
    if not known:    # that rule would fail every shader of every file
        checker._rules = [r for r in checker._rules if type(r).__name__ != "ShaderPropertyTypeConformanceChecker"]
        print("ARKIT skipped shader property types")
    checker.CheckCompliance(sys.argv[-1])
    bad = list(checker.GetErrors()) + list(checker.GetFailedChecks())
    for problem in bad:
        print("ARKIT FAIL", str(problem)[:300])
    if not bad:
        print("ARKIT ok")
