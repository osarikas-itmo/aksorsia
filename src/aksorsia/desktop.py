"""Launch the separately branded Electron shell, preserving upstream's hardened bridge."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

from freehand.runtime import auth


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[2]
    packaged = root / "desktop/dist/linux-unpacked/aksorsia-desktop"
    electron = root / "desktop/node_modules/electron/dist/electron"
    env = dict(os.environ)
    if packaged.is_file() and os.environ.get("AKSORSIA_USE_SOURCE") != "1":
        command = [str(packaged), "--ozone-platform-hint=auto"]
        env.pop("AKSORSIA_BIN", None)  # packaged shell must use its own standalone Python bundle
    elif electron.is_file():
        command = [str(electron), str(root / "desktop"), "--ozone-platform-hint=auto"]
        env["AKSORSIA_BIN"] = str(Path(sys.executable).parent / "aksorsia")
    else:
        print("Desktop runtime missing. In the source checkout run: cd desktop; npm ci", file=sys.stderr)
        return 1
    if "--smoke" in argv:
        env["FREEHAND_DESKTOP_SMOKE"] = "1"
        return subprocess.call(command, env=env)
    log_path = auth.home() / "desktop.log"
    fd = os.open(log_path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
    with os.fdopen(fd, "ab") as log:
        subprocess.Popen(command, env=env,
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    return 0
