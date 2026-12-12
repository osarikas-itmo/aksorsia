"""Launch the separately branded Electron shell, preserving upstream's hardened bridge."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

from freehand.runtime import auth


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[2]
    electron = root / "desktop/node_modules/electron/dist/electron"
    if not electron.is_file():
        print("Desktop runtime missing. In the source checkout run: cd desktop; npm ci", file=sys.stderr)
        return 1
    env = dict(os.environ)
    env["AKSORSIA_BIN"] = str(Path(sys.executable).parent / "aksorsia")
    if "--smoke" in argv:
        env["FREEHAND_DESKTOP_SMOKE"] = "1"
        return subprocess.call([str(electron), str(root / "desktop"), "--ozone-platform-hint=auto"], env=env)
    log_path = auth.home() / "desktop.log"
    fd = os.open(log_path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
    with os.fdopen(fd, "ab") as log:
        subprocess.Popen([str(electron), str(root / "desktop"), "--ozone-platform-hint=auto"], env=env,
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    return 0
