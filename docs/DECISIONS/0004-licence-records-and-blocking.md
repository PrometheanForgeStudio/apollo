# 0004 Licence records and blocking

Status: Accepted, 2026-12-18

## Context
Output goes into a commercial game sold in the EU. Code, weights and outputs carry different terms
(e.g. Hunyuan3D weights exclude the EU; BRIA RMBG-2.0 is non-commercial; DINOv3 requires attribution).

## Decision
- `LicenceRecord` per component with separate code / weights / output terms, source URL and date.
- Classifications ordered `not-applicable < commercial-clear < conditional < unknown < non-commercial < territory-restricted`; an artifact takes the worst of its components and parents.
- `commercial-clear` requires a source and a verification date. User declarations on import are at best `conditional`.
- Providers with blocking records are `unsupported` and cannot run. The existing name deny-list stays as a second guard.

## Consequences
Nothing is silently labelled cleared. Exports include LICENSES.md with conditions (e.g. "Built with DINOv3").
This is engineering hygiene, not legal advice; the owner remains responsible for final clearance.
