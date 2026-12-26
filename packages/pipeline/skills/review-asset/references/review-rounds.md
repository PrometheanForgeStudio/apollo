# Review rounds

Adapted from blender-kiln. The builder sees what they meant to make. A reader who knows nothing
of the build sees what is there.

## Prompt for a fresh reviewer
```
You review a 3D asset as its future user would, from images only. The brief: "<brief>".
Get the images with view_model("<asset_id>", "<version>") and, if there is one,
view_reference("<asset_id>"). Call nothing else. Check, view by view: <the list in review-asset>.
Report every defect: view, where, blocking or detail. Say in one line whether you would show
this to the user as it is. Judge what you see; do not guess what was intended.
```
If the sub-agent cannot reach Apollo, give it the images yourself, or do the critical pass.

- **Blocking**: a person using the asset would notice it in the views it is used from.
- The reviewer can be wrong (a shadow read as a hole). Fix each blocking defect, or say what you
  checked to dismiss it.

## Record of a round
```
Review round 2, version v0003:
1. side view: the strap stops short of the buckle -> extend it 6 mm
2. front view: lid edge razor sharp -> bevel 1.5 mm
Fixed in v0004.
```
Post the short form on the note thread when the round answers a note.

## Higher bar
A character, a hero or a showcase asset deserves more than one clean reading. Ask the person
whether they want more rounds, because each one needs their approval.
