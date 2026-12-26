# Photo projection

Adapted from blender-kiln (method from AssetFurnace's Pixel Match, image-to-3dlab, Apache-2.0).

A script copies text, a logo or precise wear as a lookalike: a stencil came out in the right font,
a few millimetres off and worn in the wrong places. The photo holds the right answer for every
surface it sees squarely. `project_photo` puts those pixels on the model's base-colour textures,
and nowhere else.

## Optional, never the default, never silent
It runs after the last fidelity round, and only when all three hold:
1. the photo carries **text, a logo or precise wear** the script did not get right;
2. the fitted camera's **silhouette overlap is 0.95 or more** (the tool refuses below);
3. **the person said yes.** Tell them it repaints the textures they have seen (a new version; the
   old one stays), and show them the other angles.

It needs a reference with a transparent background (a cut-out), set by the person on the asset's
page, and at least one textured part under the photo (bake flat materials first, texturing.md).

## Run
```
project_photo(asset_id, version, azimuth=50, elevation=20,
              exclude=["SM_AmmoBox_Handle"], erase_stencil=["#443A14"], facing=0.6)
```
- `azimuth`, `elevation`: the angles the picture was taken from, the same as the fidelity check.
  The camera is then fitted to the outline within 10 degrees of them.
- `exclude`: object or material names placed differently from the photo (a handle folded the other
  way, a lever). They receive nothing but still hide what is behind them.
- `erase_stencil`: the colour of your scripted marking, so it is removed where the photo is used.
- `facing`: 0.6 (default, the minimum) to 1: how squarely a surface must face the camera.

It returns a run id, warnings, and two pictures: the photo's view (photo, before, after,
confidence; white is where the photo is used) and the other angles (before above after).

## Read the result
- **Look at the other angles first.** It is the only view not measured against the photo. Scores
  from the photo's view are partly circular: they say the projection landed, not that the model is
  better. The fidelity numbers are not the judge either.
- Defects seen in practice: a **double marking** (photo text beside the scripted text): pass
  `erase_stencil`. A highlight or part pasted where the model has another part: `exclude` it.
  An opening painted on a flat plate: exclude it, or model the hole. Text faded near the outline:
  a limit, say so.
- Refused when the outline differs (fix the shape first), when nothing textured faces the camera,
  or when an excluded name matches nothing.
- Then look with `view_model` and check the version as usual; log what was projected.

## Limits
Measured on few objects, none organic or glossy. One photo, one camera: unseen sides keep the
scripted texture, and the seam is only as good as the exposure match. The photo's light and
highlights stay in the colour where it is trusted. A misplaced part gets the photo of what is in
front of it.
