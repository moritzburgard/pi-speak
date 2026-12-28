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

Pi loads the TypeScript extension, which only registers the `speak` tool; nothing
is probed or started at load. On `session_start` it restores the tool if needed.
In a session with a UI it also calls `ensureDaemonRunning()` in the background,
which finds or starts the daemon, and installs the Escape-key playback stop
handler; before each agent turn it adds the voice-usage guidance. A session
without a UI gets none of these, so the daemon is first checked when the `speak`
tool is called. On `session_shutdown`, the extension stops the daemon process it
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

The daemon binds loopback only and keeps the pocket-tts model resident. To find a
running daemon the extension checks its current port first, then checks the
configured port (`port` in `~/.pi/agent/speak.json`), the last port it
discovered or bound in this process, and ports 7125 through 7130 in parallel.

If none answers, it starts one, requesting ports one at a time:

1. the configured port;
2. the last port;
3. ports 7125 through 7130;
4. up to five random ports from 7200 through 7999.

The random ports are only used to start a daemon; they are never searched for a
running one.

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
