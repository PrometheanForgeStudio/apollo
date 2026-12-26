# 0004 Licence records and blocking

Status: Accepted, 2026-12-18; blocking changed to approval 2026-12-26

## Context
Output goes into a commercial game sold in the EU. Code, weights and outputs carry different terms
(e.g. Hunyuan3D weights exclude the EU; BRIA RMBG-2.0 is non-commercial; DINOv3 requires attribution).

## Decision
- `LicenceRecord` per component with separate code / weights / output terms, source URL and date.
- Classifications ordered `not-applicable < commercial-clear < conditional < unknown < non-commercial < territory-restricted`; an artifact takes the worst of its components and parents.
- `commercial-clear` requires a source and a verification date. User declarations on import are at best `conditional`.
- A blocking record is a warning, not a refusal (owner, 2026-12-26): the provider is `unsupported` until
  the Apollo user approves the warning on Models & tools, then runs like any other. The approval
  records who was warned from which country, and whether that country is outside the licence. Its output
  keeps the classification. Agents cannot approve: the route is not an MCP tool.

## Consequences
Nothing is silently labelled cleared. Exports include LICENSES.md with conditions (e.g. "Built with DINOv3").
This is engineering hygiene, not legal advice; the owner remains responsible for final clearance.
