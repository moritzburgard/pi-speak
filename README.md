# Speak — Text-to-Speech for Pi

A self-contained Pi package that gives your coding agent a voice, with eight
built-in voices and configurable playback behavior.

Built on [Speak-Turbo](https://github.com/EmZod/Speak-Turbo) (daemon + pocket-tts integration) and [pocket-tts](https://github.com/kyutai-labs/pocket-tts) (Kyutai Labs).

## Purpose

Pi coding agents communicate through text. That works for code, tables, and structured data — but it's slow and flat for conversation. Speak adds a **voice channel**: the agent speaks naturally while writing complementary text. The spoken delivery handles narration, tone, and key takeaways; the text response handles code, tables, and detail.

This creates a **summary + detail** pattern: the agent speaks the headline, then provides the details in text. No duplication, no echo — two complementary channels.

## Quick Install

```bash
pi install git:github.com/moritzburgard/pi-speak
```

The install script picks the first working Python 3.10+ interpreter, creates a
`.venv` if one is missing, and installs dependencies (pocket-tts, fastapi,
uvicorn) with pip. It then tries to pre-download the model weights (~100MB); if
that fails, installation still completes and the download is deferred to first
use.

See [docs/install-explained.md](docs/install-explained.md) for what the install script does step by step.

## Requirements

- **Pi** (provides Node.js runtime for the extension)
- **Python 3.10+** (check with `python3 --version`)
- **macOS** (for `afplay` audio playback)
- **~100MB disk** for model weights

## Architecture

```
extensions/index.ts (Pi extension)
  │  GET /health → ensure daemon is alive
  │  POST /tts → download complete WAV to a temporary file
  │  afplay temp.wav using the configured playback mode
  ▼
daemon/daemon_streaming.py (FastAPI + pocket-tts, port 7125)
  │  streams generated WAV bytes to the client
```

The daemon auto-shuts down after 1 hour idle (~100MB freed).

See [docs/architecture.md](docs/architecture.md) for a detailed technical walkthrough.

## Usage

### Tool: `speak`

| Parameter | Type   | Description | Default |
|-----------|--------|-------------|---------|
| `text`    | string | Text to speak aloud | required |
| `voice`   | string | Voice to use | `alba` |

**Voices:** alba (female, default), marius (male), javert (male), jean (male), fantine (female), cosette (female), eponine (female), azelma (female)

## Features

### From pocket-tts / Speak-Turbo

These capabilities come from the integrated TTS engine and daemon:

- **Streaming generation** — the daemon returns WAV chunks as they are generated.
  The Pi extension currently finishes the temporary WAV before starting `afplay`.
- **8 built-in voices** — male and female options (alba, marius, javert, jean, fantine, cosette, eponine, azelma).
- **Auto-shutdown** — daemon frees ~100MB after 1hr idle. No manual process management.
- **CPU only** — runs locally on Apple Silicon CPU.

### From the Pi extension

These capabilities are provided by the extension's TypeScript integration:

- **Configurable playback** — synchronous playback is the default; interrupt,
  queue, and fire-and-forget modes are available through
  `~/.pi/agent/speak.json`.
- **Self-contained** — single `pi install`, no manual path config, no external repo clone.
- **Health checks** — verifies the daemon is alive before every speak call, auto-restarts if crashed.
- **No first-use model download** — model weights are pre-downloaded during
  install when the network is available.
- **Resistant to crashes** — health checks restart the daemon automatically if it dies.

## Token Cost

Every speak call consumes context tokens. Understanding the cost helps you decide when to speak vs. write.

| Component | Approximate tokens |
|-----------|-------------------:|
| Tool call (function name + JSON wrapper) | ~25–35 tokens |
| Spoken text (appears once in tool call params) | length of text in tokens |
| Tool result (`"✓ spoken"`) | ~2 tokens |
| **Total per speak call** | **spoken text tokens + ~30 overhead** |

Speaking costs roughly the same as writing — the text appears once in the tool call parameters and is never echoed in the result. The spoken delivery is effectively free bandwidth on top of the same token budget.

## Agent guidelines

In sessions with a UI (`ctx.hasUI`), the extension adds voice behavior rules to
the system prompt every turn. Non-interactive runs such as `pi -p` get no prompt
injection. The rules govern when and how the agent uses the speak tool:

- **Use speak as your primary voice channel.** Call it when the user asks you to read, explain, or converse. Don't just say you will speak — actually call the tool.
- **Call speak at most once per turn.** Use it for the narrative headline or key takeaway. Provide complementary detail — code, tables, data — in your text response.
- **Call speak once, early, when voice is useful.** The tool returns after the
  configured playback behavior completes.
- **After speaking, do not echo verbatim.** Complementary text (code blocks, tables, additional detail) is welcome. The spoken delivery handles narration; your text handles structure.
- **When speaking, use natural spoken language.** Avoid markdown formatting, bullet points, numbered lists, emojis, bold markers, and any visual-only text conventions.
- **Use text for code, tables, syntax, and structured information.** Use voice for natural conversation, explanations, and spoken feedback.
- **Keep chain-of-thought concise.** Don't pad with long internal monologue.
- **Text and voice are complementary channels.** Use text for visual structure (tables, code) and voice for the narrative explaining it.

## Limitations

| Limitation | Notes |
|---|---|
| **macOS only** (`afplay`) | Linux `aplay` not yet supported |
| **No voice cloning** | Custom `.wav` voices not yet supported |
| **No emotion tags** | No `[laugh]`, `[sigh]` support |
| **Startup can stop another daemon** | When no candidate port answers, the current startup path runs `pkill -9 -f daemon_streaming.py` before spawning. That match is global, so it can terminate a daemon started by another checkout or Pi session. This is a known implementation risk, not an ownership guarantee. |

## Port Negotiation

Before each speak call (and at the start of a session with a UI), the extension
first looks for a running daemon and only then spawns one.

### Reusing a running daemon

`ensureDaemonRunning` checks the health of the current port. If that fails,
`daemonHealthAnywhere` checks the candidate ports in parallel: the configured
port, the port last discovered or bound in this process, and 7125–7130. A daemon
that answers is reused.

### Spawning a daemon

Otherwise the extension requests ports one at a time, in this order:

1. **Config override** — `port` from `~/.pi/agent/speak.json`, if valid (1024–65535).
2. **Last port** — the port last discovered or bound. It is kept in memory only,
   so it is not remembered after the process exits.
3. **Standard ports** — 7125–7130.
4. **Random high ports** — up to 5 unique ports in 7200–7999.

The daemon (`daemon/daemon_streaming.py`) does not limit itself to the requested
port: it tries that port through +9 and reports the one it chose as
`PORT_BOUND:{port}`, which the extension accepts. For example, it can bind 7131
when 7125–7130 are busy.

If no attempt reports a port, the extension logs:
```
[speak] All ports in use. No available port in 7125-7130 or 7200-7999. Tried: ...
```

### Configuration

Override the port in `~/.pi/agent/speak.json`:
```json
{
  "port": 7150
}
```

## Testing

See [docs/testing.md](docs/testing.md) for what the tests cover and how to run them.

## Files

| File | Description |
|------|-------------|
| `package.json` | Pi package manifest (`name: "speak"`) |
| `extensions/index.ts` | Pi extension — registers the `speak` tool |
| `daemon/daemon_streaming.py` | SpeakTurbo TTS daemon (FastAPI + pocket-tts) |
| `daemon/requirements.txt` | Python dependencies |
| `scripts/install.sh` | Setup script |
| `docs/architecture.md` | Technical architecture documentation |
| `docs/install-explained.md` | Install script step-by-step explanation |
| `docs/testing.md` | Test suite documentation |
| `tests/test_install.py` | Offline install script tests |

## Credits

- **TTS model:** [pocket-tts](https://github.com/kyutai-labs/pocket-tts) by Kyutai Labs
- **Daemon & CLI:** [Speak-Turbo](https://github.com/EmZod/Speak-Turbo) by EmZod
- **Pi integration:** [@earendil-works/pi-coding-agent](https://github.com/earendil-works/pi-coding-agent) extension API
