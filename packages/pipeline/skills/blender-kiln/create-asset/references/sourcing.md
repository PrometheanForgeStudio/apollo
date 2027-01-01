# Where the model comes from

Adapted from blender-kiln. When the brief does not say, ask: **"Shall I search the free
marketplaces or build it from scratch?"**

| Source | Tool | Best for | Trade-off |
|---|---|---|---|
| A file already in the project | `list_project_models`, `import_project_model` | the person's own work | licence is unknown until they say |
| Poly Haven (CC0) | `search_polyhaven(query, "models")` | common props, scanned | fewer subjects |
| Sketchfab / Poly Pizza | `search_market`, `get_market_model` | anything that exists | licences vary; a download needs the person's key and approval |
| Python you write | `run_build_script` | furniture, architecture, stylised, low poly, printed objects | more geometric |
| Geometry Nodes, from Python | `run_build_script` | railings, stone walls, scattering, patterns | powerful but complex |
| AI image-to-3D | `propose_run` or the person's New version form | organic and realistic forms | one dense mesh that needs repair (`ai-generation.md`) |

## Search a marketplace

1. Take keywords from the brief: material, style, era.
2. Sketchfab is `search_market(query)`; Poly Pizza `search_market(query, "polypizza")` needs the
   person's key, set on the Models & tools page: if it is refused, show Apollo's message and offer
   another source. Poly Haven is `search_polyhaven(query, "models")`.
3. Show about ten results: name, triangles, link, author and licence. Links:
   `https://polyhaven.com/a/<id>`, `https://sketchfab.com/3d-models/<id>`. The person opens them;
   do not open pages for them unless they ask.
4. When the results do not match, adjust the words ("more rustic", "oak furniture") and search
   again. After two or three misses, offer to build it instead.
5. `get_market_model(source, model_id, name, category)`. The person sees author, licence and size
   and approves the download: you cannot approve it.
6. A Poly Haven model: fetch it with `polyhaven.fetch` (change-asset skill, `references/blender.md` § Poly Haven) and import its glTF. Take 1k unless a close-up or a
   console target needs 2k (measured on one chair: 16 MB from 2k maps, 0.5 MB from 1k).

### Licences

| Licence | What it asks |
|---|---|
| CC0 (all of Poly Haven) | nothing; credit "Poly Haven (polyhaven.com)" when you used their API |
| CC BY, CC BY-SA | credit the author; say so |
| CC BY-NC | **not for a commercial game** without the person's explicit confirmation |
| unknown | say it is unknown |

Say the licence before the download, and log it (`log_asset`).

### After a download or an import

The model arrives under its source's names, at any scale. `inspect_model`: check the size in metres
(a height of 0.002 m or 568 m is a unit mistake), then in one change script rename to the
convention (`naming.md`), scale to the real size, centre it and stand it on Z = 0
(change-asset skill, `references/import-cleanup.md`).

## Build it

Recommend a method, **say why, and let the person choose**:

| When | Recommend |
|---|---|
| low poly or cartoon | a script: geometric style, clean separated parts |
| furniture or simple architecture, stylised | a script: geometric and stylised is what scripting does best |
| organic (rock, tree, food, creature), or realistic and detailed | AI generation, then repair |
| complex architecture (cathedral, ornate facade), not for print | AI generation |
| anything for print | the method follows the subject: `print-modelling.md` (a lighthouse or a windmill is a simple object: script it) |
| a character or creature | decided before the lines above, by its style: cartoon or stylised: a script, the body **one skin** (overlapping volumes or metaballs, one voxel remesh — never separate parts glued on, never one family per region on a skin that bends); realistic or detailed: AI. Ask whether it will be rigged and animated: that sets the T-pose and the animate-asset skill |

For a script: each logical part is its own object (legs, seat, back) with its material from the
start; iterate by looking. A stylised humanoid (mascot, chibi) also needs the animate-asset skill's
`references/characters.md` before the first script: hair as locks, clothes projected onto the skin,
face and hands, more review rounds. For Geometry Nodes: build the node tree with the Python API (Distribute
Points → Instance on Points, Curve to Mesh, Extrude), end with **Realize Instances**. A node tree
with a **Simulation Zone** has traps: group inputs do not reach into the zone (pass them as state
items), geometry freezes after frame 1 (only state items persist), and a Set Position is needed
after the zone's output. The export evaluates one frame: apply the result in the script if it
depends on a simulation.

## Reference images

A picture helps every method, not only AI:

| Method | How the picture is used |
|---|---|
| AI generation | the input of the image-to-3D run |
| A script | measure it: `reference-fidelity.md` |
| Geometry Nodes | spacing, density, pattern and scale of the parameters |
| Marketplace | better keywords, and judging the results |

The person attaches the picture to the asset in the web app; you read it with `view_reference`.
No picture and one is wanted: a concept image can be drawn (`ai-generation.md`), or ask for a
sketch, a photo or a screenshot first — it is free and it is theirs.
