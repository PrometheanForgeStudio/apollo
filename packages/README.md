# Shared packages

| Package | What it holds | Depends on |
| --- | --- | --- |
| `ui` | shadcn primitives from the registry, and the code highlighter | nothing here |
| `i18n` | the translation setup and the strings of the template and these packages | nothing here |
| `viewer` | GLB viewer on three.js, with its command palette | `ui` |
| `chat` | the 21 [AI Elements](https://ui.shadcn.com/docs/ai-elements) patterns, code viewer, Markdown | `ui` |
| `assistant` | the chat against the server's `/api/ai` routes, and agent-drawn UI | `chat`, `ui`, `api-client` |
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
- `assistant` needs the server's assistant routes and an `api-client` generated from them.
  Deciding who sees it (admins) is the app's job.

## Using `viewer`

Apps add it to their dependencies, `transpilePackages` and `paths`, and import
`@workspace/viewer/glb-view`. It loads Draco-compressed models with a decoder served at
`/draco/` (`apps/web/public/draco`).
