# Catalogs

A catalog installs something other people wrote, from a Git address or a folder, and keeps it up
to date. There are three:

| Catalog | An item is | Used |
| --- | --- | --- |
| `skills` | a repository with `SKILL.md` folders | `list_skills` and `read_skill`, for the assistant and external agents |
| `mcp` | a repository with `.mcp.json` or `mcp.json` | as the admin's integrations are: every call needs approval |
| `plugins` | a Claude Code, Codex or Agent Plugins repository | its skills and MCP servers; commands, agents and hooks are listed as left out |

An MCP server you only have a command or URL for is added in Settings, AI, as before.

The assistant can also run a script of an installed skill (`run_skill_script`). The admin approves
each run; it starts in `<data>/catalog-runs/`, with no sandbox.

Settings → Catalog has all of this, and so does `<app> catalog` in a terminal. `<app> catalog
export claude|agents|antigravity` copies the skills to your own agents' folders; it only ever
replaces copies it made. MCP servers are not exported.

An app suggests items with `catalog` in `app.json`: `{kind, address, ref, name, title, off}`.

## Skills that do the same job

Settings → Catalog. Each skill can be tagged with the jobs it does, by hand or from a model's
proposal that an admin saves. Where two switched-on skills share a job, the admin may choose one.
Agents are then not shown a skill that lost every job it has, and one that lost some is listed with
`use_instead`. `read_skill` still gives any switched-on skill by name, so a role or a workflow that
names one gets it. An app with projects, or the like, can keep a choice for each
(`skill_jobs.set_scopes`), which goes before the choice for all. "Compare" asks the model where the
instructions of one job's skills contradict each other; it only reports, and can miss some.

Proposals and comparisons use the review model, else the default one. Either may be an external
agent: it is asked in an empty folder, without the app's tools, with every permission denied. An
agent set up to act without asking still can.

## Adding by API

1. `POST /api/catalog/inspect` with `kind`, `address` and, if you like, `ref` (a branch, tag or
   commit; the default branch otherwise) and `name`. It fetches to one side and says what is there.
2. `POST /api/catalog` with the `hash` it returned.

Both need a signed-in admin: an access token, as an agent holds, is not enough.

## Updates

Soon after the app starts, then daily, each item is brought to what its `ref` stands for now. A
version tag moves to the newest version tag, a branch to its head, a commit stays. **New files come
into use without anyone reading them.** Turn this off with the `catalog_updates` setting.

- Before an update comes in, the review model (Settings, AI), or else the default model, reads what
  it changes. It waits for a person if the review finds something or the change is too large to
  read. If the review fails, nothing changes until it runs. With no model, or an external agent as
  the model, the update installs and is marked not reviewed. A review can miss things.
- An update that changes a licence or notice file waits too: inspect and install it to take it.
- The files from before the last update are kept. `POST .../rollback` returns to them and pins.
- `PATCH /api/catalog/{kind}/{name}` with `pinned` or `off` (entries to leave out).

Files are in `<data>/catalog/<kind>/`. An item whose files were changed on disk is not used.
Nothing of an item is run by the app, but a skill is instructions to an agent that can run things.

## A kind of your own

Register a `Kind` (`prometheus.catalog`): an id and `find(folder)`, which returns what the folder
holds or raises `SourceError`.
