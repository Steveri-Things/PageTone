#!/bin/bash
# PageTone setup for macOS and Linux (Setup.bat is the Windows one).
# Installs a private Python 3.12, the packages and the voice model, then runs a short speed test.
#   ./setup.sh               set up next to this script (a git clone, or the extracted Linux archive)
#   ./setup.sh --installer   no questions or pauses (used by install.sh and the macOS app)
# PAGETONE_RUNTIME=/some/dir puts .venv and models/ there instead (the macOS app uses its Library folder).
set -u
APP="$(cd "$(dirname "$0")" && pwd)"
RUNTIME="${PAGETONE_RUNTIME:-$APP}"
export PAGETONE_RUNTIME="$RUNTIME"
BASE="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

fail() { echo; echo "Setup did not finish: $1"; echo "Fix that and run the setup again; finished steps are skipped."; exit 1; }

echo
echo " ==== PageTone setup ===="
echo " Installs a private Python 3.12, the Kokoro voice engine and the voice model into"
echo " $RUNTIME  (about 1 GB, plus about 1.5 GB more for NVIDIA GPU support on Linux)."
echo
mkdir -p "$RUNTIME/models" || fail "cannot create $RUNTIME"

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
    echo "[1/5] Installing uv, the Python installer from astral.sh ..."
    curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh || fail "could not install uv (check the internet connection)"
    command -v uv >/dev/null 2>&1 || fail "uv was installed but cannot be found"
fi

echo "[2/5] Creating the Python 3.12 environment ..."
PY="$RUNTIME/.venv/bin/python"
if [ ! -x "$PY" ]; then
    uv venv --python 3.12 --python-preference only-managed "$RUNTIME/.venv" || fail "could not create the Python environment"
fi

echo "[3/5] Installing packages ..."
# The CPU and GPU engines share files, so both are taken out first; otherwise a second run breaks the GPU one.
uv pip uninstall --python "$PY" onnxruntime onnxruntime-gpu >/dev/null 2>&1
uv pip install --python "$PY" -r "$APP/app/requirements.txt" || fail "could not install the packages"
if [ "$(uname -s)" = Linux ] && command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
    echo "      NVIDIA GPU found - installing GPU support ..."
    uv pip uninstall --python "$PY" onnxruntime >/dev/null 2>&1
    if ! uv pip install --python "$PY" --reinstall-package onnxruntime-gpu -r "$APP/app/requirements-gpu.txt"; then
        echo "      GPU support failed to install - falling back to the processor."
        uv pip uninstall --python "$PY" onnxruntime-gpu >/dev/null 2>&1
        uv pip install --python "$PY" --reinstall-package onnxruntime -r "$APP/app/requirements.txt" || fail "could not install onnxruntime"
    fi
elif [ "$(uname -s)" = Darwin ]; then
    echo "      macOS: the voice engine runs on the processor."
else
    echo "      No NVIDIA GPU found - using the processor."
fi

echo "[4/5] Downloading the voice model ..."
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
    if [ ! -f "$RUNTIME/models/$f" ]; then
        curl -L --fail --progress-bar -o "$RUNTIME/models/$f.part" "$BASE/$f" || fail "could not download $f"
        mv "$RUNTIME/models/$f.part" "$RUNTIME/models/$f"
    fi
done

echo "[5/5] Testing ..."
"$PY" -W ignore "$APP/app/pagetone.py" --selftest || fail "the engine test failed"
echo
echo " PageTone is ready."
exit 0
