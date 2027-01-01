# Shared packages

| Package | What it holds | Depends on |
| --- | --- | --- |
| `ui` | shadcn primitives from the registry, and the code highlighter | nothing here |
| `i18n` | the translation setup and the strings of the template and these packages | nothing here |
| `viewer` | GLB viewer on three.js, with its command palette | `ui` |
| `chat` | the 21 [AI Elements](https://ui.shadcn.com/docs/ai-elements) patterns, code viewer, Markdown | `ui` |
| `assistant` | the chat against the server's `/api/ai` routes, and agent-drawn UI | `chat`, `ui`, `api-client` |
| `app-shell` | sign-in, navigation, settings pages, the dashboard cards, the feature slots | `assistant`, `chat`, `ui`, `i18n`, `api-client` |
| `flow` | the node editor's basics on [React Flow](https://reactflow.dev): canvas, toolbar, node frame and ports, groups, notes, node wheel and search, undo, layout | `ui` |
| `api-client` | types generated from the server | nothing here |
| `pipeline` | Apollo's asset pipeline (Python); not for the template | |

No package imports from an app. An app adds its own
things through `AssistantExtension` (`assistant/src/extension.ts`) and the `Feature` slots in
`apps/web/features`.

## Using `chat` or `assistant` in another app

- Add the package to `transpilePackages` in `next.config.ts` and to `paths` in `tsconfig.json`.
- Tailwind finds their classes through the `@source` lines in `ui/src/styles/globals.css`.
- Their strings are in `i18n`. Call `configureI18n` once, as `apps/web/lib/i18n` does. An
  app's own strings go in `apps/web/app-locales`.
- `assistant` needs the server's assistant routes and `api-client`'s client. Its types are its own
  (`src/schema.d.ts`): after changing those routes in the template, run `pnpm gen:package-api`.
  Deciding who sees it (admins) is the app's job.

## Using `app-shell`

An app keeps one route file per screen, which re-exports it from `@workspace/app-shell/screens/...`.
It passes what is its own to `ShellProvider` (`apps/web/components/shell.tsx`): its features, its
logo, and which paths are switched off. The app's name comes from the server's `app.json`
(`src/app.ts`). Its types are its own (`src/schema.d.ts`): after changing a server route in the
template, run `pnpm gen:package-api`.

## Using `flow`

It knows nothing of what a node does: the app gives the node types, the port colours, which
ports may be joined (`isValidConnection`) and what an upload is. The template's own pages do
not use it. Add it and `@xyflow/react` to the app's dependencies, and it to `transpilePackages`
and `paths`.

- `canvas` and `toolbar` draw the editor; `node-frame`, `group-box`, `note-card`, `reroute-card`
  and `choice-edge` are what goes on it, to wrap in the app's own React Flow node and edge types.
- `node-wheel` and `node-picker` add nodes; keep one `createShortcuts("<app>.nodes")` for both.
- `use-history`, `use-keys`, `use-file-drop`, `connect` and `graph` (layout, cycles, copy and
  paste) are the behaviour around it. Copy and paste has no keys of its own: bind them with
  `use-keys`.

## Using `viewer`

Apps add it to their dependencies, `transpilePackages` and `paths`, and import
`@workspace/viewer/glb-view`. It loads Draco-compressed models with a decoder served at
`/draco/` (`apps/web/public/draco`).
