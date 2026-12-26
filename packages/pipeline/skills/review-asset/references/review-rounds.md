# Review rounds

Adapted from blender-kiln.

## The intent, written before the first primitive
A session that has not decided what the object looks like builds the first thing that works (a
plain orange shirt and blue shorts, one material, nothing in its hands). Log it with `log_asset`
before building; the review compares against it:
- **Palette**: 3 to 5 colours, each with a role (main, secondary, accent, metal, light), from the
  brief, reference or brand when there is one. One accent, not five.
- **Materials**: one per physical material, at least three on an object of several parts (wood,
  iron, leather, glass), each with its own roughness. Flat values are fine for a stylised asset.
- **Finishes**: at least three: bevels on every visible edge, wear where hands go, a detail at
  each end (rivets, caps, stitching, a cuff, a buckle). These read as quality.
- **A character**: a design sheet: role, signature silhouette, costume layers, a prop.

## Prompt for a fresh reviewer
```
You review a 3D asset as its future user would, from images only. The brief: "<brief>".
Get the images with view_model("<asset_id>", "<version>"), again with views=["under"], and, if
there is one, view_reference("<asset_id>"). For a motion round also
view_model("<asset_id>", "<version>", clip="<name>", frames=8) for each of <clips>. Call nothing else. Read the clay sheet first. Check,
view by view: <the lists from review-asset>. Report every defect: view, where, blocking or
detail. End with one line: would you show this to the user as it is? Do not guess what was
intended; judge what you see.
```
If the sub-agent cannot reach Apollo, give it the images, or do the critical pass yourself. For a
motion round, add the numbers from `check_model(..., "motion")`.

## The log of a round (`log_asset`)
```
Review round 2, v0003:
1. side view: the strap stops short of the buckle, 4 mm gap -> extend it 6 mm into it
2. close-up: lid edge razor sharp -> bevel 1.5 mm, 2 segments
3. back view: plain, no seam -> add the hinge pins and a weld line
dismissed: "hole under the rim" -> under view shows it closed, a shadow
fixed in v0004; round 3 next
```
Read it back with `read_asset_log` before the next round or after a break. A round answering a
note also gets a short reply on the note.

## When a fix round is a note round
1. `list_notes(asset_id)`: `state` open, waiting, changed, done, declined; `last_error` says why
   the newest try failed. `view_note(asset_id, note_id)` shows the close-up and the screenshot:
   "this bit" means nothing without them.
2. Read the whole thread before retrying: do not redo what was already tried. A note made on an
   earlier version: trust object and material names over the pinned point.
3. Change it in Blender (change-asset skill), import with `note_ids=[...]`, then look from the note's side and one other.
4. `reply_to_note`: one sentence that answers the note, then one line per change with before ->
   after, in the person's words ("likeness to the photo", not "silhouette IoU"):
```
Done: the hoops are thicker.
- Hoop height: 2 cm -> 5 cm, 15 mm proud of the wood
- Triangles: 2,202 -> 2,410
```
5. A question, or a change you will not make, is a reply too. Never mark a note done: the person
   does that, after looking.
Use `add_note` to leave what a review found and you did not fix.
