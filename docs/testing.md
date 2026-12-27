# Testing

> See [README.md](../README.md) for package overview.

## Overview

The Vitest suite in [`extensions/index.test.ts`](../extensions/index.test.ts)
covers the Pi extension. It mocks external dependencies (file system, HTTP, child
processes, fetch, and OS), so it runs without the Python daemon or audio hardware.

[`tests/test_install.py`](../tests/test_install.py) runs the real
`scripts/install.sh` offline to check Python interpreter selection.

### Running Tests

```bash
npm test          # Run Vitest test suite
npm run typecheck # TypeScript type checking (tsc --noEmit)
python3 tests/test_install.py # Install script tests (needs a Python 3.10+ on PATH)
```

### Test Infrastructure

**Framework:** Vitest with Node environment
**Config:** `vitest.config.ts` — discovers `extensions/**/*.test.ts` with 30s timeout

**Mocked dependencies:**
- **`node:fs`** — `readFileSync`, `unlinkSync`, `createWriteStream`, `existsSync`
- **`node:child_process`** — `spawn`, `execSync`
- **`node:http`** — `get`, `Agent`
- **`node:os`** — `homedir` (returns `/Users/testuser`)
- **`fetch`** — global stub for HTTP audio downloads
- **Pi SDK** — `registerTool`, `on`, `getAllTools`, `onTerminalInput`, `registerProvider`, `getActiveTools`, `setActiveTools`, `exec`, `events`
- **ReadableStream** — (see [Writing Mock Helpers](#writing-mock-helpers) for examples)

## Test Exports

The production module exports testing helpers prefixed with `_`:

| Export | Purpose |
|--------|---------|
| `_prepareText(text)` | Text sanitization |
| `_loadConfig()` | Config file loading |
| `_daemonHealth()` | HTTP health check |
| `_ensureDaemonRunning()` | Daemon startup with retry |
| `_stopDaemon()` | Daemon shutdown |
| `_getDaemonReady()` | Daemon ready state flag |
| `_getDaemonProcess()` | Spawned daemon process handle |
| `_getCurrentPlayback()` | Current playback state |
| `_setDaemonReady(val)` | Set daemon ready state |
| `_setDaemonProcess(proc)` | Set daemon process handle |
| `_setCurrentPlayback(val)` | Set current playback state |
| `_getPlaybackController()` | Playback controller instance |
| `_speakText(text, voice, signal?)` | Core speak logic |

## Test Categories

### Text Sanitization

`prepareText()` strips all markdown before sending to TTS. Each test verifies a specific markdown construct is removed while preserving readable text.

| Test | Verifies |
|------|----------|
| Code fences removed | ``` blocks stripped |
| Inline code removed | Backtick-wrapped code stripped |
| Links converted | `[text](url)` → `text` |
| Headings stripped | `# ` through `###### ` removed |
| Bold asterisks stripped | `**text**` → `text` |
| Bold underscores stripped | `__text__` → `text` |
| Italic stripped | `*text*` and `_text_` → `text` |
| Strikethrough stripped | `~~text~~` → `text` |
| List markers removed | `-`, `*`, `+`, numbered lists stripped |
| Table pipes removed | `|` → `` |
| Whitespace normalized | Multiple spaces/crlf → single space |
| Combined input | All constructs tested together |

### Config Loading

`loadConfig()` reads `~/.pi/agent/speak.json` and falls back gracefully.

| Test | Verifies |
|------|----------|
| Valid config | Correctly parses voice, port, playbackMode |
| Missing file | Returns empty config without error |
| Invalid JSON | Returns empty config without error |

### Daemon health and startup

Covers direct and cross-port health checks plus startup retry logic.

| Test | Verifies |
|------|----------|
| Health 200 OK | `true` when daemon responds with 200 |
| Health non-200 | `false` for any non-200 status |
| Health network error | `false` on HTTP error event |
| Health timeout | `false` after 2s timeout |
| Startup already healthy | Skips spawn if daemon already up |
| Startup fails | Retries 12×500ms, returns false on failure |
| Existing daemon on another port | Selects the responding candidate port |
| No responding candidate | Returns no matching port |

### Port fallback and shutdown

Covers fallback constants and state, persisted-port preference, standard and
high-port attempts, terminal exhaustion, and owned-daemon shutdown.

### speakText

Core HTTP download → file write → `afplay` flow with error handling.

| Test | Verifies |
|------|----------|
| Daemon unavailable | Returns false if daemon fails to start |
| Abort before download | Cleans up temp file when signal aborted |
| Empty response body | Throws error, cleanup triggered |
| Cleanup on error | Temp file removed on any failure |
| Cleanup on daemon error | Non-200 response triggers cleanup |
| Successful playback | Completes the temporary WAV before starting `afplay` |

### Playback Modes

`PlaybackController` supports four modes.

| Test | Verifies |
|------|----------|
| Synchronous | Default mode, blocks until afplay done |
| Interrupt | Kills current playback, starts new one |
| Queue | Chains plays sequentially |
| Fire-and-forget | Non-blocking, returns true immediately |
| Queue drain race | Items pushed during drain are still consumed |

### Extension Registration

Covers Pi SDK integration, the Esc handler, and interactive versus
non-interactive behavior.

| Test | Verifies |
|------|----------|
| Tool registration | `registerTool` called with correct API |
| Esc handler | `onTerminalInput` registered on session_start |
| Esc stops playback | Kills afplay, removes temp file, clears state |
| Non-Esc passthrough | Other keypresses return undefined |
| Tool re-register | Re-registers if not in `getAllTools()` |
| No re-register | Skips if already present |
| Interactive guidelines | With `hasUI`, `before_agent_start` adds voice guidelines to the system prompt |
| Interactive warm-up | With `hasUI`, `session_start` probes for a daemon; nothing happens at load |
| Non-interactive run | Without a UI, no daemon spawn or health probe, and the prompt is unchanged |
| Session shutdown | Calls `stopDaemon()` on `session_shutdown` |

## Adding New Tests

1. Write tests in `extensions/index.test.ts` using Vitest patterns
2. If your test needs an internal function, add an `export function _name()` wrapper in `index.ts`
3. Run `npm test` to verify
4. Run `npm run typecheck` to ensure no type regressions

## Writing Mock Helpers

Common patterns used by the test suite:

**ReadableStream mock (simplified for clarity):**
```ts
function mockReadableStream(chunks: Uint8Array[]) {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}
```

**Spawn process mock (simplified for clarity):**
```ts
function mockSpawnProcess({ exitCode = 0 }) {
  const proc = {
    on: vi.fn((event, cb) => {
      if (event === "close") setImmediate(() => cb(exitCode));
    }),
    kill: vi.fn(),
  };
  return proc;
}
```

**HTTP get mock (health check):**
```ts
mockHttp.get.mockImplementation((_url, _opts, cb) => {
  const req = { on: vi.fn(), setTimeout: vi.fn(), destroy: vi.fn() };
  setImmediate(() => cb({ statusCode: 200 }));
  return req;
});
```
