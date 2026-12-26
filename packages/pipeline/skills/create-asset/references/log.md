# The production log

Adapted from blender-kiln. Every asset has a log, kept by Apollo: `read_asset_log(asset_id)` reads
it, `log_asset(asset_id, text)` adds to it. Entries are only ever added, never changed, so write what
happened, and the last "Checkpoint" line is the current one.

It exists so that another session (or another agent) can go on where you stopped, and so that a
change that was tried and undone is not tried again.

## When to write

- After the brief is confirmed, before the first script (the config and the intent).
- After each run you looked at: what it was, what it measured, what you changed, kept or undid.
- After each review round: findings and fixes.
- Before you stop for any reason: a Checkpoint.

**A step is not done until the log says so.** Write at the end of each step, not at the end of the
work: a session that stops halfway resumes from the log.

## Template

First entry:

```markdown
## Config
- Type: {type} | Target: {engine, export} | Tier: {tier} | Style: {style}
- Brief: {confirmed wording}
- Assumptions: {size, camera elevation, unseen sides, anything you decided alone}
- Reference image: {attached / none}; details read from it: [...]
- Intent: palette {colour: role}; materials {name: finish}; parts and how they join

## Checkpoint
Last completed step: brief. Next: build.
```

Later entries, only the lines that apply:

```markdown
## v0002 — {what this version is} ({date})
- Source: {script / marketplace url / file / AI: provider, seed, prompt exactly}
- Built/changed: {one line}
- Measured: {triangles}, {size m}, checks: {uv/print/fidelity numbers}
- Import: {faces}, size, bounding box | Cleanup: {before} -> {after} faces, operations
- Textures: zones [{zone}: {set or colour}] | Export: {format}, {file size before -> after}
- Against the reference: {close / partial / loose} match
- Looked at: {views, close-ups}; seen wrong: [...]
- Kept / undone: ...
- Licences: {resource}: {licence} {attribution}

## Checkpoint
Last completed step: {step}. Next: {step}. Open: {what is unfinished}.
```

Prompts for concept images go in exactly as sent, with where they were drawn and each later edit, so
they can be reused. After projecting the picture onto the model, log the fitted IoU, the change and
the parts excluded.

With a reference image, one line per comparison: `v{n}: silhouette {iou}, face {iou}; changed {one
thing}; kept or undone`. For a print, one line per printed part: `{part}: PASS/FAIL, {dimensions} mm,
{parts} part(s), supports yes/no, smallest scale {N}%, warnings ...`.
