# Development priorities

The shipped extension provides daemon health checks and restart, bounded port
fallback, Markdown sanitization, Escape-to-stop, four playback modes, and error
propagation to the model. Current behavior lives in
[`architecture.md`](architecture.md); completed changes live in the
[`CHANGELOG`](../CHANGELOG.md).

## Open work

- **Streaming playback:** pipe generated audio into a player that can begin
  before the complete WAV is downloaded. The current `afplay` path waits for the
  whole temporary file.
- **Volume and rate controls:** expose supported player controls through the tool
  and configuration without changing existing defaults.
- **Linux playback:** add and verify a Linux player rather than assuming
  `afplay`.
- **Bounded retry:** retry a failed daemon response only when doing so cannot
  duplicate audible playback.
- **Long-playback progress:** surface useful status without adding repeated
  spoken or textual output.

Each change must keep abort cleanup, non-overlap guarantees for synchronous and
queue modes, clear tool errors, and the existing local-only daemon boundary.
