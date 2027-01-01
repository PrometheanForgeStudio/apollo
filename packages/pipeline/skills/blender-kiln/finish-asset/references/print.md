# 3D printing

Adapted from blender-kiln. `check_model(asset_id, version, "print")` says whether a mesh is
printable; a PASS means it should slice, not that a print was tried.

## Scope: the method follows the subject
- **A simple object** (turned or geometric, stylised): closed primitives and exact unions.
- **A stylised figure** (cartoon animal, mascot, from a drawing or description): metaball
  families, then one voxel remesh.
- **A realistic likeness of a real person or animal from a photo: say before starting that
  scripted modelling does not reach it.** Metaball ellipsoids and cones passed every check and
  were unacceptable to look at. Offer the subject as a stylised figure, an image-to-3D generation
  repaired for print, or a check of a model they bring.
- **A mechanical part** (carries a load, a lid must close, a size to a tenth): say a CAD tool is
  right (build123d, CadQuery, OpenSCAD). Go on only if they take it as decorative, and log it.
- **A model they bring**: check it; flatten its nearly flat faces (below).

## What a printable mesh is
- **Sealed**: every edge shared by exactly two faces.
- **Consistent normals**; a part of negative volume is inside out unless it is a cavity.
- **Every part held**: on the bed, or crossing, inside or within one extrusion of a held part.
- **All still there**: a repair can give a perfect manifold that lost most of the object (the
  MANIFOLD boolean dropped everything but one block, and the slicer accepted it).
- **Walls** at least 0.8 mm FDM, 0.5 mm resin; **overhangs** past 45 degrees need supports or
  another orientation.

## Modelling for the printer
How to build a printable model, figures included, is in the create-asset skill:
`read_skill("create-asset", "references/print-modelling.md")`. Read it before the first
primitive. What follows is checking and hand-over.

## Separate parts and assemblies
Apollo's print files come from one asset. A part that must be its own file or colour is its own
asset: `duplicate_model` once per part, and delete everything else in Blender, keeping the
part where it is (do not move its origin). Export each, then check them together:
`check_model(first, v, "print", assembly=["second/v0001", "third/v0001"], parts=N)`. Each is
checked closed, the overlap measured (warned past 1 %), and their union checked as one object; the
scale limit is the thinnest part's. A 3MF of the whole model already keeps its objects apart, so
colour parts that are separate objects in one asset need no split for the slicer.
Tell the person how to load them (all STLs together, "one object with multiple parts", one
filament per part; on a single-colour printer the same filament), say the first thing: **these are
one print in several colours, not parts to assemble**, where supports go (under snout, wings,
elbows, a curled tail) and the brim for small feet.

## A model you bring
`import_project_model`, check it. Faces that should be flat and are not, or a base a degree off,
print as they are: `export_model(asset_id, version, "stl-flat")` flattens faces within 0.3 mm of a
plane and snaps those within 1 degree to the axis. It keeps curves, folds, waves, bevels past
8 degrees, small steps and real slopes; it fills no holes, changes no triangle list, moves no vertex
past the tolerance, writes a new file. The result carries its report. Apollo's check reads the
version, not this file: check the version, say the flattened file is unchecked and ask them to open
it in the slicer. Holes are not filled; the person decides.

## Like the photo
A print is held and seen from every side. The first photo-built version of a carved figure passed
every check and was "not alike at all".
1. The photo method applies in full (create-asset/references/reference-fidelity.md).
2. Read openings on their **outer edge**, not their shadow (the cut wall shows as a lit band):
   tracing the dark gave a mouth three times too thin and eyes half size.
3. Wall and groove depths come from the photo too; the process minimum is a floor, not the value
   (at 1.2 mm a shell read as paper). Offset an inner wall from the outer, do not step it.
4. **Cut along the photo's camera line**, not straight back: at elevation θ a front point looks
   lower; cut along z cos θ + y sin θ = v. Cut straight, one figure's openings sat 4.9 mm low. The
   top outline at θ > 0 is the back of the shoulders. Give each cutter its depth and look at the
   opposite side: a through cutter engraved a ghost's eyes on its back and every check passed.
5. **Measure the face, not only the outline**: the silhouette stayed 0.90 while the mouth went
   from a line to a grin. Read the face gaps in the fidelity report and `face_overlay`. It is an
   alarm, not a judge: it counts a lit cut wall as body, drops thin lines and reads a groove's
   shadow as a detail.
6. **Iterate until the gaps stop closing** (no two-round cap for print): one change per round.
   Undo a change that lowers the face measure by more than 0.01, unless the pictures show the
   measure is blind there (outer edge, thin line, groove shadow) and you log why. A move under
   0.01 is noise. On an illustration judge on silhouette and crops. A gap two rounds could not
   close is the method's limit: log it and say it. Each round costs time: let the person cap
   them. Whenever joints or cuts changed, look close at the joints and cut edges before stopping
   (`view_model(mode="matcap", close=[...])`): that found a plateau and steps the numbers missed.
   Log every round's numbers. Then show the side by side: they decide it is alike.
7. Colour the preview from the photo, one material per region, sampled on a lit area. After a voxel
   remesh give each face back its part's material (nearest part by BVH), then look at boundaries.
8. **Supports are normal for what the photo shows** (teeth, paws, belly): check with
   `supports=True`, say the print needs them. Design out overhangs only where nobody looks. When
   openings look onto a ceiling, choose and say: one part with a bridged ceiling and supports
   removed through the openings (default); two parts split on a line the photo already has; or no
   cavity, openings as one-wall pockets painted dark.
9. Photo colours are a question for the person: paint (groove edges) or separate filament parts
   (pegs, clearance 0.2 to 0.3 mm a side, unmeasured: offer the coupon).
10. Nothing the photo does not show: the unseen side stays plain and closed, and you list it.

## The check
```
check_model(asset_id, version, "print", process="fdm",
            height_mm=..., parts=1,
            slice=False, supports=False, brim_mm=None, assembly=None)
```
- `height_mm` **scales** the model before checking: to read it at another size, never to state the
  brief's height (a file modelled at size needs none).
- `parts`: how many separate bodies there should be. `assembly`: other assets' parts.
- `against_version`: after a repair or a remesh, the version it was made from, to find a lost part
  or a changed size. One part at a time, not with `assembly`. Dimensions may differ 3 %, volume
  10 % (volume only when both are sealed), after scaling to the same height. So a small cut such as a
  peg hole proves little here: measure it on a section. For a colour-split figure, check the uncut
  solid before splitting it.
- `slice`: confirm with PrusaSlicer, only if it is on the machine's PATH (else refused). With it,
  `supports` and `brim_mm` apply. It catches what counts do not (empty layers, floating parts), but
  slices open meshes without complaint: an extra judge, never the only one. FDM only.

**PASS needs** no open and no non-manifold edge, consistent normals, no floating or inside-out
part, nothing lost against `against_version` and, sliced, manifold, no empty layer, nothing floating.
Edges are counted raw: only vertices at exactly the same place are one.
**Warnings** (report each with its number): thin walls, overhang share, self-intersections,
crossing parts, point contacts, zero-volume slivers, slicer stability notes. Thin spots are listed
in the report (`thickness.thin_at`, millimetres): look at them with `view_model(...,
close=[[x, y, z, 12]])`. The rim of an engraving on a round wall reads thin: look before
thickening, but a real thin wall is fixed. **The smallest scale** line (`min_scale`) says below
what scale the walls fail: a slicer shrinks every wall with the model. It counts walls only (not an
engraving's depth or a bar's width), is always a scale of the model as built (`height_mm` does not
move it), and a `height_mm` under it is a warning.

**It does not check**: walls on a slant (read thinner), a real printer profile (the 0.4 mm FDM,
0.05 mm resin fuse distance and one-layer bed tolerance are defaults), resin slicing, orientation,
supports generation, hollowing or drain holes, build volume, clearances between moving parts, or
whether self-intersections matter (a slicer merges overlapping solids; parts that only touch are not
counted). Overhangs are a share of faces past 45.5 degrees: whether supports are needed is the
slicer's answer, not that share.

## Fix and hand over
Fix failures in Blender, import, and check again; a step that turns PASS into FAIL is undone.
Export `stl` or `3mf` only after PASS, or say exactly what fails: never call it printable
otherwise. Give: the height it was modelled for, "do not shrink below N %; enlarging is safe" (for
assemblies the largest part limit holds for all; a scaled joint wants a new clearance), whether it
needs supports or a brim, the orientation of each part, what is unmeasured, and that no print was
tried. Put the print instructions in your reply and in `log_asset`, in the person's language, not only
check figures: a person looking at four STLs asked how the scarf would get round the neck.

## Reporting a check, and the coupon

Quote each failure and warning as the check gives it. Before suggesting `stl-flat`, say which faces
look uneven, with a matcap close-up. The `coupon` export takes `coupon_shape` (`diamond`, a peg lying
on its side, or `round`, a peg standing up), `coupon_peg_mm` and `coupon_clear_mm`: match the joint
the model uses.
