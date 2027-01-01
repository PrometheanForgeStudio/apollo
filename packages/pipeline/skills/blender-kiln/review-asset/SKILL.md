---
name: review-asset
description: Look at a model version in Apollo, run its checks, and say what is wrong and how to fix it, in rounds with a fresh reader. Use after every new version, before export, or when someone asks what an asset is, where it stands, or whether it is good.
---

# Review an asset

Reviewing changes nothing. To fix what you find, use the change-asset skill. Reply in the
language the person writes in.

## What the person is looking at
"This", "here", "what am I looking at", "the one that is open": call `get_selection` before asking.
It gives the page, asset and version, camera, view settings, animation and the spot clicked last.
The clicked point is y up; in Blender or a close-up it is (x, -z, y). `get_view_image` shows their
view as they see it.

To show them something: `open_model`, then `set_camera` or `set_view` (`shading="clay"` for the
shape, `"normals"` for shading seams, `"faces"` for flipped faces and holes, `"uv"` for stretching),
`compare(against="v0001")` for before and after, `play_clip` for a motion; then ask them to look.
These need the asset page open in their browser; if a tool says none is, ask them to open it.

## Why rounds
A session that looks once, judges it "fine" and ships, ships what the person calls ugly.
Measured on blender-kiln, where this method comes from: a character built with the rules alone and
looked at twice was rejected; a mascot built over six rounds on the model and three on its motion,
with a written critique each time, was liked. The rounds were the difference.

| The asset | Rounds | Stop |
|---|---|---|
| A prop, an object, a scene piece | at least 1, at most 8 | two fresh reviewers in a row find nothing blocking |
| A character, mascot or creature, or a brief that says showcase, hero or high quality | at least 6, at most 12 | the same, every line of the design intent shows; then rounds on the motion |
| Built from a photo | at most 2 rounds reshaping proportions; then rounds on surface, finish and assembly | the same |
| For 3D printing | see finish-asset `references/print.md` | print check PASS and the gaps stop closing |

A prop has no minimum beyond the two clean readings. At the cap, stop, and list in the hand-over
what is still wrong. A defect that comes back after two fixes is the method's fault, not the
dose's: rebuild that part another way.

**Each fix round costs time**, and fixes run without approval. Say at the start how many rounds you expect and let the person set a lower cap. The default is the table, not one
clean reading.

## One round
1. `show_asset(asset_id, version)`: size, triangles, validation, licence.
2. `view_model(asset_id, version)`: two sheets, in materials and in plain clay. Each reads: top row
   front, three-quarter left, three-quarter right; bottom row right side, back left, close-up of
   the top. **Read the clay sheet first**: paint hides a part out of place (an ammo box went
   through eight rounds with its latch off centre, seen only once the paint was gone).
3. See what the sheets do not: `view_model(asset_id, version, views=["under"])`, and close-ups at
   every joint, engraving or suspect spot with `close=[[x, y, z, size], ...]` (millimetres, z up,
   the front is -y; add azimuth and elevation to choose the side). `mode="matcap"` shows the
   geometry alone. A rigged model is shown in its rest pose here.
4. `inspect_model(asset_id, version)`: open and non-manifold edges, separate pieces, materials,
   textures, object names. No approval needed. Numbers never replace a look, and a look never
   replaces the numbers.
5. With a reference image: `view_reference(asset_id)` and compare side by side.
   For a rigged or animated model add `view_model(asset_id, version, clip="walk", frames=8)`,
   one call per clip (names from `inspect_model`).
6. Checks that apply:
   - `check_model(asset_id, version, "motion")` for every animated model.
   - `check_model(asset_id, version, "uv")` if it has, or will get, textures.
   - `check_model(asset_id, version, "print")` if it will be printed (`process="resin"`).
   - `check_model(asset_id, version, "fidelity", azimuth=..., elevation=...)` if there is a
     reference. Set the angles the picture was taken from, or the numbers mean nothing.
7. **Have it read by a fresh reviewer** (below).
8. **Write the critique before changing anything** with `log_asset`: your defects and the
   reviewer's, numbered, each with where, in which view, **blocking** or **detail**, and the fix;
   or "nothing found", with what you checked. "Looks good" is not a round.
9. Fix every blocking defect (change-asset), all in one script when they touch different parts.
   Two changes to the same material go one per round: done together they have regressed a surface
   while each read "applied". Then start the next round on the new version.

## The fresh reviewer
The builder reads the sheets as the author: it sees what it meant to make. With rounds but no
outside reader, a session wrote "nothing found" over a chair with black holes in its rosette, hair
that read as three horns, locks showing bare scalp, and skin patches on shoulders.
- If your harness has sub-agents, start a **new one every round**. If not, do a separate critical
  pass: reread only the brief, then look again as a hard-to-please user.
- Give it only the brief as the person wrote it, the asset id and version, the reference if any,
  and the lists below. **Not** the log, your scripts, your intent, or what you just fixed.
- A blocking defect is one a person using the asset would notice in the views it will be seen in.
- The reviewer can be wrong (a shadow read as a hole). Fix each blocking defect or log what you
  checked to dismiss it. Fix details when cheap.
- **Stop on two clean readings**: when a reviewer finds nothing blocking, and you neither, brief a
  second new reviewer the same way. If it finds something, that round goes on.
Prompt and log format: `references/review-rounds.md`.

## If you cannot see images
Run the checks, say plainly that nobody has looked at the model, and ask the person to. Do not
call it reviewed.

## What to look for, on every asset
- **Silhouette** reads at a glance from the front and three-quarters; one signature shape.
- **Proportions** against the brief or the real size; parts a hand uses are sized for a hand. It
  stands on the ground, origin at the base.
- **Materials**: as many as the intent says, none left default grey, no stand-in colour.
- **Colour**: the palette holds; no stray saturated colour; the accent used once or twice.
- **Edges**: no razor-sharp CG edge where a real object is worn or bevelled.
- **Finishes**: every one the intent lists (bevels, wear, caps, rivets, stitching) is visible in a
  close-up.
- **Parts**: nothing floats, nothing pokes through, nothing is missing; parts enter one another;
  straps follow surfaces.
- **Assembly** (clay, side and back views, square on): what sits on a symmetric object's axis is
  centred on it; parts the real object lines up are lined up; nothing sticks past the outline that
  the brief or reference does not show.
- **Back and underside**: not left open or plain because the front was the brief.
- **Surface**: no black patches (flipped normals), no smeared or stretched texture.

## What to look for, on a character
All of the above, plus: hair (no helmet, horns, straw, bald nape, stair-stepped edge at the
temples); face (eyes, brows, smile, nose); hands (a thumb); accessories big enough to read; every
line of the design intent. Look at it in matcap close up, at rest.
Then, once rigged and animated, rounds on the motion, ending the same way: eyelids or parts that
fly off, hips that roll, a head that bobs, sliding feet, knees that snap straight for a frame, a
hand through the body, a prop that leaves the hand. Look at frames of each clip from the front and
side (`view_model` with `clip`) and run the motion check. Some of these show only in movement: ask
the person to play the clips too (`play_clip` shows the one you mean).

## From a photo
Reshaping to the photo stops after two correction rounds: pushed further, a lantern's posts were
narrowed to fit the photo's perspective and moved away from the real object. That freezes sizes and
proportions changed only to raise a score. It does not freeze build errors: a part off centre, out
of line or sticking out is fixed at any round. Spend the later rounds on surface, finish and
assembly, and run the fidelity check again at the end: a silhouette drop of more than 0.01 is undone.
Judge colour, glass and wear against the photo (the pictures the fidelity check returns,
`view_reference` with `crop`), not against the studio light of the sheets.

## Status and inspection
- **"Where does it stand?"**: `list_assets`, `show_asset`, `list_runs`, `list_notes` and
  `read_asset_log`. Report version, triangles, size, what waits for approval, open notes, licence,
  and the next step.
- **"What is this file?"**: `inspect_model` for a version, `list_project_models` then
  `inspect_project_model(path)` for a file not yet in the library. Report faces and triangles,
  vertices, objects, materials, textures with sizes, size in metres, bones, clips. For a print, add
  the `print` check (the file must be an asset first) and quote each failure; never call a file
  printable on statistics alone.
A table of checks to report is in `references/validation-checklist.md`.

## Honesty
- Report failed checks with their numbers.
- A view you did not get, you did not check. Say so.
- Passing checks do not mean it looks right. Looking right does not mean checks pass.
- Say what was not verified (engine, phone, printer).

## References (`read_skill("review-asset", path)`)
- `references/review-rounds.md`: design intent, reviewer prompt, log format, note replies.
- `references/validation-checklist.md`: what Apollo checks, and scripts that measure and clean.
