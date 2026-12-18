#!/bin/bash
# The macOS app's start program (PageTone.app/Contents/MacOS/PageTone).
# The program files are inside the app; Python and the voice model go in
# ~/Library/Application Support/PageTone/runtime, because a signed app must not change.
# The first start, and the first start after an update, run the setup in a Terminal window.
CONTENTS="$(cd "$(dirname "$0")/.." && pwd)"
BUNDLE="$(dirname "$CONTENTS")"
APP="$CONTENTS/Resources/PageTone"
SUPPORT="$HOME/Library/Application Support/PageTone"
export PAGETONE_RUNTIME="$SUPPORT/runtime"
PY="$PAGETONE_RUNTIME/.venv/bin/python"
STAMP="$PAGETONE_RUNTIME/installed-version"
VERSION="$(tr -d ' \r\n' < "$APP/version.txt")"

if [ -x "$PY" ] && [ -f "$PAGETONE_RUNTIME/models/kokoro-v1.0.onnx" ] && [ "$(cat "$STAMP" 2>/dev/null)" = "$VERSION" ]; then
    exec "$PY" "$APP/app/gui.py" "$@"
fi

mkdir -p "$PAGETONE_RUNTIME"
CMD="$SUPPORT/PageTone setup.command"
{
    echo '#!/bin/bash'
    echo 'clear'
    printf 'export PAGETONE_RUNTIME=%q\n' "$PAGETONE_RUNTIME"
    printf 'if /bin/bash %q --installer; then\n' "$APP/setup.sh"
    printf '    echo %q > %q\n' "$VERSION" "$STAMP"
    echo '    echo; echo "PageTone is ready and opens now. You can close this window."'
    printf '    open %q\n' "$BUNDLE"
    echo 'else'
    echo '    echo; echo "Setup did not finish. Check the internet connection, then open PageTone again."'
    echo 'fi'
} > "$CMD"
chmod +x "$CMD"
open -a Terminal "$CMD"
