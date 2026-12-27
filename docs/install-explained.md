# Install Script Explained — `scripts/install.sh`

This file explains what happens when you run `pi install speak` or execute `install.sh` directly.

## Step-by-step

### 1. Find the package root

```bash
PACKAGE_DIR="$(cd "$(dirname "$0")/.." && pwd)"
```

Resolves `scripts/` to the package root directory. Works regardless of where the package is installed on disk.

### 2. Find Python 3.10+

The script tries `python3.13`, `python3.12`, `python3.11`, `python3.10`, then
`python3`. Each one found on `PATH` is asked to check its own version with
`sys.version_info >= (3, 10)`. The first that passes is used and reported as
`Found Python X.Y`. Interpreters that are too old or fail to run are skipped.

pocket-tts requires Python ≥ 3.10. If no candidate passes, the script prints an
error and exits.

### 3. Create virtual environment

```bash
if [ ! -d "$VENV_DIR" ]; then
    "$PYTHON" -m venv "$VENV_DIR"
fi
```

Creates `.venv/` inside the package directory if it doesn't exist. This isolates
Python dependencies from the system. An existing `.venv/` is reused as is.

### 4. Install Python dependencies

```bash
"$VENV_DIR/bin/pip" install -q -r "$PACKAGE_DIR/daemon/requirements.txt"
```

Installs `pocket-tts`, `fastapi`, and `uvicorn` into the virtual environment. These are the runtime dependencies for the TTS daemon. If pip fails, the
installation stops with an error.

### 5. Pre-download model weights

```bash
"$VENV_DIR/bin/python3" -c "
from pocket_tts import TTSModel
TTSModel.load_model()
"
```

Downloads the ~100MB pocket-tts model weights into Hugging Face's cache
(`~/.cache/huggingface/`). This avoids a model download during the first speak
call.

This step is best-effort. If it fails (e.g. no internet during install), the
script still completes and the daemon downloads the model on first use.

## Why this approach

- **Isolated dependencies** — packages go into the `.venv` inside the package, not
  into the system Python. The `.venv` still relies on the interpreter that
  created it, and model weights live in the Hugging Face cache outside the package.
- **Pre-download avoids a first-use download** — when it succeeds, the first
  speak call does not have to fetch the model.
- **Version detection prevents cryptic errors** — without it, an older interpreter leads to a confusing `pocket-tts` install failure.
