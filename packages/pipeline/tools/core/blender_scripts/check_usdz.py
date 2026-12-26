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
    checker.CheckCompliance(sys.argv[-1])
    bad = list(checker.GetErrors()) + list(checker.GetFailedChecks())
    for problem in bad:
        print("ARKIT FAIL", str(problem)[:300])
    if not bad:
        print("ARKIT ok")
