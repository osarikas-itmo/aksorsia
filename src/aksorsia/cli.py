"""Isolated entry point. Never imports or migrates FreeHand credentials."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from aksorsia import __version__


def bootstrap() -> Path:
    root = Path(os.environ.get("AKSORSIA_HOME") or Path.home() / ".aksorsia").expanduser().resolve()
    if root == (Path.home() / ".freehand").resolve():
        raise ValueError("AKSORSIA_HOME must not point at the FreeHand installation.")
    os.environ["AKSORSIA_APP"] = "1"
    os.environ["AKSORSIA_HOME"] = str(root)
    os.environ["FREEHAND_HOME"] = str(root)
    from freehand.runtime import auth
    from freehand import brand
    auth.AGENT_NAME = "Aksorsia"
    auth.USER_AGENT = f"aksorsia/{__version__}"
    brand.NAME = "Aksorsia"
    brand.SLOGAN = "Your work. Your tools. Your context."
    brand.MARK = [" ▄████▄ ", " █ ▀▀ █ ", " █ ▄▄ █ ", " ▀████▀ "]
    brand.ALONG = [" 000000 "] * 4
    brand.WIDTH = 8
    return root


def main(argv: list[str] | None = None) -> int:
    try:
        bootstrap()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    raw = sys.argv[1:] if argv is None else list(argv)
    if raw == ["--version"]:
        print(f"Aksorsia {__version__} (FreeHand core 0.1.5)")
        return 0
    if raw and raw[0] == "update":
        print("Aksorsia updates are local Git merges. See docs/aksorsia/UPSTREAM.md; no upstream binary installed.")
        return 0
    if raw and raw[0] == "desktop":
        from aksorsia.desktop import main as desktop_main
        return desktop_main(raw[1:])
    if raw and raw[0] == "media":
        from aksorsia.media_cli import main as media_main
        return media_main(raw[1:])
    from freehand.cli import main as upstream_main
    return upstream_main(raw)
