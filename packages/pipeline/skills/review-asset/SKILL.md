---
name: review-asset
description: Look at a model version in Apollo, run its checks, and list what is wrong with fixes. Use after every new version, or when someone asks if an asset is good.
---

# Review an asset

Reviewing changes nothing. To fix what you find, use the change-asset skill.

## Steps
1. `show_asset(asset_id, version)`: size, triangle count, validation, licence.
2. `view_model(asset_id, version)`: two pictures of front, side, back, three-quarter and
   close-up views, in its materials and in plain clay. Look at **every** one; judge shape on clay.
3. If there is a reference image, `view_reference(asset_id)` and compare side by side.
4. Run the checks that apply:
   - `check_model(asset_id, version, "uv")` if it has, or will get, textures. On flat colours
     its stretch, flipped and overlap warnings change nothing: leave them.
   - `check_model(asset_id, version, "print")` if it will be 3D printed (resin: add `process="resin"`).
   - `check_model(asset_id, version, "fidelity")` only if there is a reference image.
5. Have a fresh reader judge the images:
   - If your harness has sub-agents, start a new one each round. Give it only the brief, the
     asset id and version, and the list below. Not your script, plan or earlier findings.
   - If not, do a separate critical pass: reread only the brief, then look at the images again
     as a user who is hard to please.
6. Write the findings, numbered: where, in which view, **blocking** or **detail**, and the fix.
   "Looks good" is not a review: say what you checked.
7. Fix blocking defects (change-asset), then review the new version again.

If your model cannot see images, run the checks, say plainly that nobody has looked at the
model, and ask the person to. Do not call it reviewed.

## What to look for
- **Size** matches the brief, in metres. It stands on the ground, origin at the base.
- **Silhouette** reads at once from the front and at three quarters.
- **Parts**: nothing floats, nothing pokes through, nothing is missing. Things that should be
  centred or aligned are.
- **Materials**: no default grey, one material per physical material, colours as intended.
- **Edges**: no razor-sharp edge where a real object is bevelled or worn.
- **Back and underside**: not left open or plain by mistake. No view shows the underside:
  say so, or ask the person to turn the model in the web app.
- **Surface**: no black patches (flipped normals), no smeared or stretched texture.

## When to stop
- Stop when a fresh review finds nothing blocking.
- Each round costs the person an approval. Put all fixes you found into one script, except two
  changes to the same material, which go one at a time.
- After 3 rounds with defects left, stop and tell the person what is still wrong. Do not keep
  submitting scripts.
- A defect that returns after two fixes: rebuild that part another way.

## Honesty
- Report failed checks with their numbers.
- A view you did not get, you did not check. Say so.
- Passing checks do not mean it looks right. Looking right does not mean checks pass.

## References (`read_skill("review-asset", path)`)
- `references/review-rounds.md`: the reviewer's prompt and the log of rounds.
- `references/validation-checklist.md`: scripts that measure and clean.
