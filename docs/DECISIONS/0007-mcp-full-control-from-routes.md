# 0007 Full control over MCP, built from the REST routes

Status: Accepted, 2026-12-25

## Context
The web app talks to the FastAPI server, which runs the pipeline CLI and its processes. The owner
wants other agents to control everything the app can over MCP. Until now MCP only read.

## Decision
A token can be marked full control. It gets one MCP tool per REST route, built from the OpenAPI
schema and run by calling that route in-process as the token's owner. Sign-in, passwords and MCP
tokens are left out, and so are streams that only end when a run or job does.

## Consequences
- Agents and the web app share the checks and behaviour; a new route is a new tool with no extra work.
- Nobody approves an agent's call: review gates, deletes, licence acceptance and paid services included.
- The list is long (about a hundred tools), which costs an agent context.
- The assistant in the chat is unchanged, and so are read-only tokens.

## Alternatives
- A hand-written tool per action: a second list to keep in step with the routes.
- The web app talking MCP: loses the typed API client, sessions and plain file transfers.
