# Architecture

`pi-speak` has three runtime layers:

```text
Pi extension (`extensions/index.ts`)
  -> loopback HTTP
FastAPI daemon (`daemon/daemon_streaming.py`)
  -> complete temporary WAV
macOS `afplay`
```

## Extension lifecycle

Pi loads the TypeScript extension, which registers the `speak` tool and starts a
health check for the daemon. On `session_start`, it restores the tool if needed
and installs the Escape-key playback stop handler. Before an agent turn it adds
the voice-usage guidance. On `session_shutdown`, it stops the daemon process it
owns.

Startup has a broader current side effect. If no candidate daemon responds,
`ensureDaemonRunning()` executes `pkill -9 -f daemon_streaming.py` before it
spawns a child. That process-name match is global and can terminate a daemon
started by another checkout or Pi session. Shutdown remains limited to the
extension's child, but startup is not ownership-scoped today; treat the global
kill as a known risk to remove, not as the desired lifecycle contract.

Every tool call sanitizes Markdown from the spoken text, checks the daemon, and
waits for the configured playback controller. A failed daemon request or audio
process returns `isError: true` to the model.

## Daemon and port selection

The daemon binds loopback only and keeps the pocket-tts model resident. The
extension probes ports in this order:

1. `port` from `~/.pi/agent/speak.json`;
2. the last port selected during this extension process;
3. ports 7125 through 7130;
4. up to five random ports from 7200 through 7999.

The daemon exposes `GET /health` and `POST /tts`. It streams generated WAV bytes
and exits after one hour without a request. The extension restarts it on demand.

## Playback boundary

The client writes the complete `/tts` response to a temporary WAV before it
starts `afplay`; audio playback is not currently streamed. The playback mode in
`~/.pi/agent/speak.json` controls what happens when calls overlap:

- `synchronous` waits for playback and is the default;
- `interrupt` stops the current file before playing the new one;
- `queue` serializes files;
- `fire-and-forget` starts playback without awaiting it.

Temporary files are removed on completion, failure, and abort. Escape stops the
current `afplay` process and removes its file.

## Configuration

```json
{
  "voice": "alba",
  "port": 7125,
  "playbackMode": "synchronous"
}
```

The implementation in `extensions/index.ts` is authoritative for lifecycle,
port order, and playback behavior. Run `npm test` and `npm run typecheck` after
changing it.
