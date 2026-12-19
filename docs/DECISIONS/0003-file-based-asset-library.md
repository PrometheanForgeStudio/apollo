# 0003 File-based asset library

Status: Accepted, 2026-12-18

## Context
Assets need versions, artifacts, provenance and validation records. Apollo is single-user and local;
jobs already persist as folders of JSON.

## Decision
`<source_assets>/library/<asset-id>/asset.json` plus `vNNNN/version.json` and per-stage folders.
Atomic writes (temp file + rename), an exclusive-create lock per running version, schema ids
`apollo.asset/1`, `apollo.version/1`, `apollo.validation/1`.

## Consequences
Inspectable, diffable, portable, survives crashes and server restarts. Listing thousands of assets
needs an index file later (rebuildable from the folders). No cross-asset queries without scanning.

## Alternatives
SQLite: better queries, but opaque to humans and agents, and a second source of truth next to files.
