# Animation

Adapted from blender-kiln (MIT). The preset clips and retarget are from image-to-3dlab
(Apache-2.0); see `muse/kiln/NOTICE` in the muse repository.

A rig needs a joint at every bend (`references/rig-pipeline.md` § Hand-built). Two generators
tried on a one-bone-per-leg rig both gave unusable motion.

## Rules for any scripted motion

Each comes from a cycle that looked wrong until it was measured.

1. **Drive a bone in its own rest frame.** A bone's local Y is not "up": a cat's `Hips` lies along
   the body, so a bob written as local Y moved the hips 1.8 cm forward and back and 1 mm up.
   Convert world offsets (snippet below).
2. **Solve the IK pole angle from the rest pose, never guess it.** With the target at rest, search
   the angle that leaves the chain at its rest rotation. A guessed -90° turned a cat's elbows
   forward; the solved value was +90°.
3. **Keep legs bent.** Size stride and hip height so no leg passes about 95 % of its length. The
   rejected first walk peaked at 101 % (locked, read as too long); the approved one at 93 %, hips
   15 % of a leg lower, stride 11 % of the body. Lower the hips no further than the legs need: on a
   short-legged mascot, 15 % read as stalking prey; 5 % to start, 8 % settled.
4. **Measure a rotation's sign before using it.** Rotate +0.2 rad and see which way a far point
   goes. An assumed sign tipped a sitting cat nose down.
5. **Loop exactly.** A cycle of P frames has P distinct poses, 0..P-1, **plus a closing key at P
   equal to key 0**: a glTF clip lasts to its last key and wraps there; without it the seam jumps
   (0.045 m at once on one walk).
6. **Judge motion in motion and with numbers.** A contact sheet showed a jump as a body lying flat;
   the hip height said it rose 0.32 → 0.61 m.
7. **Hold paws level**: a copy-rotation to the rest orientation keeps them flat through the stride.

For objects: each rigid part 100 % to one bone (a lid is a solid), measure the hinge's sign, and use
anticipation, overshoot and a bounce on the slam (change-asset skill, `references/animation-props.md`).

```python
# rules 1, 2 and 4, for a change script
def rest_offset(rig, bone_name, world_offset):
    """A world offset, as a pose-bone location in that bone's own rest frame."""
    bone = rig.data.bones[bone_name]
    return (rig.matrix_world.to_3x3() @ bone.matrix_local.to_3x3()).inverted() @ mathutils.Vector(world_offset)

def probe_sign(rig, bone_name, axis, child, want=(0, 0, 1)):
    """+1 if turning bone_name about its local axis by +0.2 rad moves `child`'s head toward `want`."""
    pb = rig.pose.bones[bone_name]
    pb.rotation_mode = "XYZ"
    bpy.context.view_layer.update()
    before = (rig.matrix_world @ rig.pose.bones[child].tail).copy()
    setattr(pb.rotation_euler, axis, 0.2)
    bpy.context.view_layer.update()
    moved = (rig.matrix_world @ rig.pose.bones[child].tail) - before
    setattr(pb.rotation_euler, axis, 0.0)
    return 1 if moved.dot(mathutils.Vector(want)) > 0 else -1

def pole_angle(rig, bone_name, chain_length, target, pole):
    """The IK pole angle that leaves the chain as it rests (target and pole are bone names)."""
    import math
    chain = [rig.pose.bones[bone_name]]
    while len(chain) < chain_length:
        chain.append(chain[-1].parent)
    ik = chain[0].constraints.new("IK")
    ik.target, ik.subtarget, ik.chain_count = rig, target, chain_length
    ik.pole_target, ik.pole_subtarget = rig, pole
    def error(deg):
        ik.pole_angle = math.radians(deg)
        bpy.context.view_layer.update()
        return sum((pb.matrix.to_quaternion().rotation_difference(pb.bone.matrix_local.to_quaternion())).angle
                   for pb in chain)
    best = min(range(-180, 180, 5), key=error)
    ik.pole_angle = math.radians(best)
    return best, round(math.degrees(error(best)), 2)
```

## Keys by script

For moves no preset has. In Blender, on the rigged version:

```python
import math
rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
scene = bpy.context.scene
fps = scene.render.fps
ad = rig.animation_data or rig.animation_data_create()
ad.action = None                       # a new clip: the others stay on their tracks
action = bpy.data.actions.new("Nod")
ad.action = action
pb = rig.pose.bones["Head"]
pb.rotation_mode = "XYZ"
P = 24
for i in range(P + 1):                  # rule 5: P + 1 keys, the last equal to the first
    pb.rotation_euler.x = math.radians(15) * math.sin(2 * math.pi * i / P)
    pb.keyframe_insert("rotation_euler", frame=i + 1)

def fcurves(action):
    """Blender 4.4+: curves live in a channelbag per slot and strip; action.fcurves is gone."""
    for layer in action.layers:
        for strip in layer.strips:
            for slot in action.slots:
                bag = strip.channelbag(slot)
                if bag:
                    yield from bag.fcurves

for curve in fcurves(action):
    for key in curve.keyframe_points:
        key.interpolation = "LINEAR"   # or BEZIER for eased moves
track = ad.nla_tracks.new()
track.name = "Nod"
track.strips.new("Nod", 1, action)
ad.action = None
pb.rotation_euler.x = 0
print("clips", [a.name for a in bpy.data.actions], "fps", fps)
```

- A clip that is not on a track (or active) is **not exported**. Never remove a clip that was there.
- `keyframe_insert` on shape keys needs Object Mode. Never key bone scale except for squash (the eye
  blink): scale down a hierarchy shears.
- The scene's frame rate is 24. Preset clips are 30 fps: their timing survives because keys keep
  their times, but compare each clip's length with `inspect_model` after the run.
- Secondary motion nobody asks for and everyone notices: head nods twice per stride, ears take
  where the head was 3 frames before (×2, so they lag and overshoot), each tail segment waves 0.55
  rad later than the one before, a blink or two.

## Humanoid presets

Clips generated once with NVIDIA Kimodo (21 motions, two takes each, and a woman's walk). Licence:
*Licensed by NVIDIA Corporation under the NVIDIA Open Model License*; NVIDIA claims no ownership of
the outputs; commercial use allowed. **Put that notice in the hand-over.**

| Motion | Seconds | Loops | Motion | Seconds |
|---|---:|---|---|---:|
| idle | 4 | yes | jump | 2.5 |
| walk, walk_woman | 4 | yes | wave, cheer | 3 |
| run | 3 | yes | punch, kick, hit_react | 2 |
| sneak | 4 | yes | dance | 5 |
| fight_stance | 4 | yes | sit, death, roll, strafe_left, punch_combo | 3 |
| sword_swing, roundhouse, flying_kick | 2.5 | | kata | 5 |

Parameters (`animate-3d` or `character-3d`):

| Parameter | Value |
|---|---|
| `motions` | comma list of the names above |
| `loop` | `yes` (default): idle, walk, walk_woman, run, sneak, fight_stance also get an in-place `<name>_loop`, the whole take kept as `<name>_full`. One-shots keep their name |
| `speed` | above 1 plays faster |
| `take` | `A` (default) or `B` |
| `stiff_fingers` | `yes` holds the fingers still |
| `calm` | `yes`: walk, run, sneak with less hip and head swing. **Use it on a chibi or big head** |
| `blink` | `yes`: blinks in every clip; needs bones `LeftEye` and `RightEye` |
| `no_fix` | `feet`, `arms` or `feet,arms`: skip those corrections, to compare |

A motion asked again replaces its clip; other clips stay. Game code: play `_loop` clips, and move
the character at the root speed (`ground_speed_m_s` of the clip `_full`, or the check's report).

What the retarget does, each measured before and after:
1. Bones are found by name (by tree shape, an arm without a hand got the forearm's turn: arm through
   body 13,638 → 1,679 mm² on a dance).
2. **Feet are planted** while standing, a two-bone solve moves thigh and shin, hips drop where a leg
   cannot reach (21 mm at most); a near-straight knee bends to the thigh's front (else it flipped
   backward around heel strike).
3. **Arms are kept out of hips and belly**, the added swing capped at 25° (uncapped, arms went back
   to an A-pose).
4. Loops: the window whose end matches its start, the mismatch spread over it, hips' travel removed.
5. `calm`: hips' roll ×0.25, yaw ×0.4, sway ×0.5, spine and neck ×0.4, head roll and yaw ×0.25,
   before the feet lock. On a mascot: hips 18.8° of roll → 4.7°, read as a waddle before.
6. `blink`: the eye squashed along the face's up axis, `…EyeShine` highlights shrunk away; 3 frames
   closing, 1 held, 4 opening at 24 fps; one in a walk or run, three in an idle with a double, none
   on a loop's seam. **A character with eyes blinks: add it.**

Measured on two SkinTokens rigs (slide mm/s · under floor mm · arm through body mm² · seam):

| Character | Move | Result |
|---|---|---|
| Child | walk / run / jump / dance | 2.7·0·377·0.69 / 0.8·0·159·1.05 / 0.7·0·74 / 1.0·0·84 |
| Generated humanoid with a fused right hand | walk / run / jump / dance | 10.6·0.5·858·1.20 / 5.4·0·481·1.20 / 3.5·0.2·2,029 / 8.4·0.2·973 |

Limits: an arm without a hand bone is not cleared and misses the arm target. The idle loop can seam
at 1.1-1.8×, fight_stance at 1.5× with its fists in the chest. A walk is a walk forward: no style
beyond `speed`, `take`, `calm`. A prop weighted to a hand counts as arm: animate without it and add
it back, and never give a one-handed move (`wave`) to the hand that holds it.

## Quadrupeds: idle and walk

A lateral-sequence walk (one paw every quarter cycle, 60 % on the ground) and a breathing,
glancing idle, baked to FK keys, checked before writing: the stride shortens or the hips lower until
legs stay at 95 % or less, and **the run fails if they cannot**. Needs the Mixamo names
(`references/rig-pipeline.md`). Ears, tail and blinks move when those bones exist.

| Parameter (with `body=quadruped`) | Value |
|---|---|
| `motions` | `idle`, `walk` or both |
| `period` | frames of a walk cycle, 32 |
| `stride` | share of the body length |
| `crouch` | share of a leg the hips drop |
| `lid_blink` | axis and angle that close `LeftEyelid`/`RightEyelid`, like `Y:114`; without it no blink |

Clips: `idle_loop`, `walk_loop`. The version records the walk's root speed (0.106 m/s on a 0.4 m
cat): move the character at that speed or the feet skate.

**Measure `lid_blink` on the model** (rule 4): turn a lid bone by ±140° about each axis in a check
script and print how far the lid covers the eye. `X:140` closed one cat's lids (-0.39 open, +0.54
shut; -140 reached only +0.08); a dog's closed at +114° about Y, checked with a grid of rays over
the eye.

## Motion from a sentence (UniMate)

UniMate generates motion for any rigged skeleton from a sentence; it reads the topology and the
**joint names**. Code MIT; **the checkpoints are CC BY-NC 4.0: non-commercial use only**, and its
motions count as covered. Say so before proposing it for anything that may be sold. It is off until
the person approves that licence warning and downloads it (about 3.2 GB) on **Models & tools**; do
not propose a run before `list_providers` shows it usable. macOS and Linux, with an Apple or NVIDIA
GPU; about 18 s of generation per clip on an M4 Pro, 6.5 min end to end for 2 prompts × 2 samples.

| Parameter (`animate-3d`) | Value |
|---|---|
| `text_motions` | one description per line. Never in the same run as `motions` |
| `text_reps` | samples per description, 4 by default (never fewer: they differ more than prompts) |
| `text_loop` | `yes` (default): keeps the sample that loops best, cut into a `_loop` clip |
| `text_take` | which sample to keep when not looping |
| `text_seed`, `text_cfg` | seed; prompt adherence (3 by default; 5 helped a run) |
| `text_annotation` | corrected joint labels as JSON, when a run read a joint wrong |
| `force` | `yes` runs it on a four-legged rig against the measured result |

Facts that matter:
- **The new version holds only the described clips**: UniMate re-poses the rig into a T-pose of its
  own. Earlier clips stay in the earlier version.
- Write like its captions: start with **"An object"**, one motion, no description of the character.
- Ask for motion **in place**. On a four-legged test rig, 8 samples each: "An object walks in
  place." 8 of 8; "walks forward." **0 of 8** (slides with still feet); "jumps forward." 6 of 8,
  often too high; "crouches down." 4 of 8; "runs forward." 5 of 8.
- **Never for a quadruped's walk**: unusable on four of them, the author's example included.
- Its samples are kept in the version, 2 s each (60 frames at 30 fps, carried as 48 at 24 fps). Ask the
  person to look before using one.
- The run labels the joints by itself, without stopping for review. If a `text_annotation` file is
  corrected for a four-legged rig, label the hind leg *Thigh / Shin / Fetlock / Foot* (`…Foot` →
  *Fetlock*, `…ToeBase` → *Foot*): that is how its training data names it.
- Raw clips seam at 2-10 times the frame step; looped ones 0.5-1.2 times.
- Against the presets on standard moves it slid 120-960 mm/s against 1-10; a reviewer preferred the
  presets for walk and run and UniMate for a dance.

## The motion check

`check_model(asset_id, version, "motion")` measures every clip (humanoids with these bone names;
a clip it cannot measure says why):

| Field | Meaning | Target |
|---|---|---|
| `foot_slide.mm_s` | a standing foot sliding | under 50 |
| `floor.below_mm` | deepest skin under the floor | under 5 |
| `skin.mean_arm_body_mm2` (also `worst_…`, `by_pair_mean_mm2`) | arm through body, rest crossings removed | under 500 |
| `seam_x_step` | loop step against the mean frame step (loop clips) | 1.2 or less |
| `knee_pops.count` | a knee snapping 8° or more for one frame | 0 |
| `standing_foot_pitch.max_abs_deg` | sole off flat while standing | 5 or less |
| `swing_foot_pitch.max_deg` | toes pointing down in the air | 40 or less |
| `ground_speed_m_s`, `travel_m` | what the game should move it at | report |

Report a line per clip and every missed target. A one-shot's seam is its own end: ignore it.
Quadrupeds: the gait run itself refuses locked legs; judge the rest by eye. A sit or a death puts
skin near or through the floor by design; say what you see.

## Not possible here
Motion from a video, and Mixamo's library (the person can download Mixamo clips themselves and
import the animated file).
