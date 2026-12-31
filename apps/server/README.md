# Apollo server

Self-hosted admin dashboard backend for Apollo projects: users, settings, and AI.

## Develop

Needs [uv](https://docs.astral.sh/uv/). From `apps/server`:

```sh
uv sync                 # create .venv from uv.lock
uv run pytest -q
uv run ruff check . ../../packages/engine-server ../../packages/studio-server
uv run apollo serve --data-dir ../../.dev-data/dev --reload
```

## Run

```
apollo serve
```

The API is served under `/api`. First visit `/api/auth/status` — if `setup_required` is
`true`, create the first admin account with `POST /api/auth/setup`.

## Forgotten password

An admin can reset anyone's password on the Users page. If nobody can sign in, run this on
the server, with the same `--data-dir` the server uses:

```sh
uv run apollo reset-password <username>
```

It asks for the new password and signs that user out everywhere.

## Configure

Environment variables are prefixed with `APOLLO_`, e.g.
`APOLLO_PORT=8420 APOLLO_DATA_DIR=~/.local/share/apollo`.
To serve the web UI from the same server, run `pnpm build` and set
`APOLLO_WEB_DIR` to `apps/web/out`.

Signed-in admins find the API docs at `/api/docs`.

`apollo serve` also takes `--host`, `--port` and `--data-dir`, which win over the environment.

## Secrets

AI provider keys and integration tokens are encrypted with `secret.key` in the data folder,
created on first use. Back it up with the database: without it they have to be entered again.
