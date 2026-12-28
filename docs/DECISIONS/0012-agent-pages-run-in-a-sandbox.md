# ADR 0012: a page the agent writes may run in a sandbox

Status: **Accepted** (2026-12-28), with the WebRTC limit below: scripts run, with the warning
beside the block.

## Context

`show_ui` draws a fixed set of blocks and ran nothing the model wrote. Calculators, diagrams and
small tools need code.

## Decision

A `custom` block holds one HTML document. It runs only when the person presses Run, and its code
can be read first. It runs in two nested frames with `sandbox="allow-scripts"` (no
`allow-same-origin`) under `default-src 'none'`, with inline scripts and styles, `data:` media and
`frame-src 'none'`. There is no message channel back to the app.

## Checked in Chromium, with a hostile page and a local trap server

Stopped: reading the app, its cookies or storage; fetch, beacon, WebSocket, images, scripts,
stylesheets, link hints, ping, forms, workers, popups; navigating the frame or the app away.

**Not stopped: WebRTC.** The prelude removes its constructors, but a frame the page makes has its
own, and Chromium has no policy against it. Packets reached the trap. A page written to do so,
for instance after a prompt injection, can send out whatever the model put into it.

Not checked: Firefox, Safari, DNS lookups from `dns-prefetch`.

## Consequences

The web app carries a second kind of agent output to review, and the warning has to stay true when
the sandbox changes. Porting the chat to the template carries the same limit.

## Alternatives

1. Keep scripts, with the warning shown beside the block (chosen).
2. Run no scripts: static HTML and SVG only. This closes the leak and loses calculators.
3. Keep scripts, but off until a setting turns them on.
