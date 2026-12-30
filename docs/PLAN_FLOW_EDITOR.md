# Plan: React Flow's Pro features in Apollo

Proposed 2026-12-30. Only the first step, no lost saves, is built. It covers all 16 examples listed at
<https://reactflow.dev/examples/pro-examples>.

**Scope (owner, 2026-12-30):** leave none out, because Apollo might get diagrams later. So each
feature works on any React Flow canvas, not only on a workflow.

## Rules

- **Our own code.** The Pro examples' source comes with a paid subscription, and the two public
  pages read (the list and `/pro`) do not say it may go into an open-source repository. Apollo is
  Apache-2.0. Build each feature from its behaviour and the public React Flow API and docs; do not
  read or copy Pro source. The library itself is MIT (`@xyflow/react` 13.1.0, already a dependency).
- **Two layers.** `lib/flow/` and `components/flow/` hold the features and know only React Flow's
  nodes and edges, so diagrams can use them and they can move to a package. The workflow editor and
  the diagram canvas each translate their own document to and from that.
- **One undo step per action.** Make `useHistory` generic over the document, not only `Graph`.
- Put a new dependency on the screen that needs it: load it when the feature is first used.

## The 16

| # | Pro example | Workflows | Diagrams | Step |
| --- | --- | --- | --- | --- |
| 1 | Copy and Paste | yes | yes | A |
| 2 | Undo and Redo | built | yes | A |
| 3 | Helper Lines | yes | yes | B |
| 4 | Node Position Animation | yes | yes | B |
| 5 | Auto Layout | yes | yes | B |
| 6 | Force Layout | yes | yes | B |
| 7 | Dynamic Layouting | yes, from ports | yes, with placeholders | B |
| 8 | Selection Grouping | built | yes | C |
| 9 | Dynamic Grouping | yes | yes | C |
| 10 | Expand and Collapse | yes | yes | C |
| 11 | Edge Routing | yes | yes | D |
| 12 | Editable Edge | yes | yes | D |
| 13 | Server Side Image Creation | yes | yes | E |
| 14 | Collaborative | yes | yes | E |
| 15 | Shapes | no, nodes have ports | yes | F |
| 16 | Freehand Draw | yes | yes | F |

One thing comes from the Pro templates (Workflow Editor and AI Workflow Editor), not the examples:
a **drag-and-drop component library** (step F, owner 2026-12-30), which the workflow editor does
not use. The rest of those templates' listed features are in Apollo or in this plan.

## First: no lost saves

**Built** on branch `fix/workflow-save-conflict` (2026-12-30); what follows is the problem it fixes.

`PUT /workflows/{id}` writes over whatever is there, including an agent's change. Return a revision
(hash of the file) on read, send it on save, answer 409 if it differs, and offer reload or
overwrite. Cover the agent tools and an asset's own workflow. Size S. Do it before the steps below.

## A. Shared core and clipboard

- Create the two layers and the generic `useHistory`; move the editor's keys into them.
- **Copy, cut, paste, duplicate** (M): selected nodes, the edges between them and selected groups,
  new ids, pasted at the pointer, through the system clipboard as marked JSON.
  - Workflows: carry the subgraph definitions and inputs the nodes use, renaming a different one of
    the same name; skip a node the target may hold only once (`NodeKind.only`) and say which; refuse
    a subgraph inside itself (`reaches`).

## B. Layout and movement

- **Helper lines** (M): line up edges and centres while dragging and snap within a few screen
  pixels, drawn in `ViewportPortal`. Commit the snapped position on drag stop. Alt turns it off.
- **Position animation** (S): after arrange, undo and redo, update positions each frame for about
  300 ms so that edges follow. Off with `prefers-reduced-motion`.
- **Auto layout** (M): a choice of `@dagrejs/dagre` (MIT), `d3-hierarchy` (ISC) for trees and
  `elkjs` (EPL-2.0), top-down or left-to-right, using measured sizes. Keep today's `arrange` as the
  workflow default until a new one is clearly better.
- **Force layout** (M): `d3-force` (ISC) with rectangle collision, so a new or pasted node never
  overlaps another; an optional running layout for diagrams.
- **Dynamic layouting** (M): drop a connection on empty canvas, or press "+", and the new node is
  connected and placed in one step. Workflows offer only types that fit the port. Diagrams also show
  placeholder nodes that turn into real ones on click.

## C. Grouping

- **Selection grouping** (S): built for workflows. In the shared layer, group a selection with React
  Flow's `parentId`, and ungroup.
- **Dynamic grouping** (M): drag into or out of a group, with the target highlighted. Workflows keep
  their rule (the node's top-left corner is inside); diagrams use `parentId`.
- **Expand and collapse** (M): fold a group, or everything downstream of a node, and lay out again.
  Hidden workflow nodes still run. Add `collapsed` to `Group` in the TypeScript type and in
  `tools/core/workflow/schema.py`.

## D. Edges

**Routing** (L). Lines go around nodes in right angles, and parallel ones are spread apart.

| Option | For | Against |
| --- | --- | --- |
| `libavoid-js` 0.5.0 (recommended) | Spreads parallel lines; incremental | LGPL-2.1-or-later; a `.wasm` file to serve |
| `@tisoap/react-flow-smart-edge` 5.0.1 | MIT, small to add | Finds a path for each edge on its own, so lines can lie on each other |
| Our own router | No licence or dependency | Much more work to reach the same result |

- `lib/flow/routing.ts` takes node rectangles and port positions and returns points per edge. One
  router per canvas, updated with `moveShape`. Groups and hidden nodes are not obstacles.
- A custom edge draws the points with rounded corners. "Curved or routed" is a switch remembered in
  the browser; curved is the default and the fallback while the file loads or if it fails.
- Copy the `.wasm` to `public/` at build time, since the web app is a static export.
- First a trial: route the largest workflow template and measure drag smoothness and download size.
  If it stutters, use a web worker or reroute when the drag ends.

**Editable edge** (M): drag, add and remove points on a line, saved as `points` on the edge
(`GraphEdge` and the workflow schema). A line with its own points is left alone by the router.

**Licences:** keep `libavoid-js` and `elkjs` unmodified, as separate files that can be replaced, and
ship their licence texts. This is a reading of the licences, not legal advice.

## E. Sharing

- **Picture of a graph** (M): "Download PNG" and SVG in the browser with `html-to-image` (MIT). Then
  the server side: a headless browser opens a render page and saves the picture, so agents can see a
  graph. The browser is installed from the app's Models & tools page, Downloads tab, with approval.
- **Live co-editing** (L): `yjs` (MIT) in the browser and a WebSocket room per document on the
  server (for example `pycrdt-websocket`). Shows others' pointers and selections. It needs
  per-person undo in place of `useHistory`'s, authorisation on the socket, and agents' file writes
  merged into the open room. Do it last of all: it changes how every edit above is stored, so
  build those edits as small operations on the document.

## F. Diagram canvas, shapes, freehand

Shapes and most diagram behaviour above need somewhere to run and be tested.

- **Diagram canvas** (M): a small page on the shared layer, with a document `apollo.diagram/1` saved
  in the project. It is a host for these features, not a finished diagram product.
- **Shapes** (S): flowchart shapes as nodes, resizable, with text.
- **Component library** (M): a shared panel in `components/flow/` that lists components, with
  search; drag one onto the canvas to add it where it is dropped, in one undo step. Diagrams fill it
  with shapes. Clicking or pressing Enter on an entry adds it too. The workflow editor does not use
  it (owner, 2026-12-30): it keeps the Add button and node wheel. Touch needs its own trial.
- **Freehand draw** (M): strokes with `perfect-freehand` (MIT), saved in the document. Workflows
  gain a `drawings` list in the schema.

## Order

No lost saves, then A, B, C, D, F, E. One PR per feature. The diagram canvas can move earlier if
diagrams become wanted sooner.

## Checks for each PR

- `pnpm lint && pnpm check:i18n && pnpm typecheck && pnpm build`; text in every locale.
- A browser test; schema changes also need pipeline tests and `docs/PIPELINES.md`.
- Say what was not tried (Windows and Linux keys, touch, large graphs).
