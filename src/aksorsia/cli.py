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
    os.environ["AKSORSIA_VERSION"] = __version__
    os.environ["AKSORSIA_HOME"] = str(root)
    os.environ["FREEHAND_HOME"] = str(root)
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
    if raw and raw[0] in ("accounts", "swap"):
        from aksorsia.profile_cli import main as profile_main
        return profile_main(raw)
    if raw and raw[0] == "desktop":
        from aksorsia.desktop import main as desktop_main
        return desktop_main(raw[1:])
    if raw and raw[0] == "voice":
        import argparse
        import subprocess
        parser = argparse.ArgumentParser(prog="aksorsia voice", description="Render locally using a running Voice Studio.")
        parser.add_argument("command", choices=["render"])
        parser.add_argument("script", type=Path)
        parser.add_argument("--out", type=Path, required=True)
        parser.add_argument("--timeout", type=int, default=3600)
        parser.add_argument("--unix", type=Path)
        args = parser.parse_args(raw[1:])
        studio = Path.home() / "voice-studio"
        if not (studio / "studio/production.py").is_file():
            parser.error("Voice Studio client not found in ~/voice-studio")
        command = [sys.executable, "-m", "studio.production"]
        if args.unix:
            command.extend(["--unix", str(args.unix.resolve())])
        command.extend(["render", str(args.script.resolve()), "--out", str(args.out.resolve()),
                        "--timeout", str(args.timeout)])
        return subprocess.run(command, cwd=studio).returncode
    if raw and raw[0] == "media":
        from aksorsia.media_cli import main as media_main
        return media_main(raw[1:])
    if raw in (["--help"], ["-h"]):
        print("Aksorsia — Osarikas' AI workstation\n"
              "Extra commands: accounts [--show-email], swap [NUMBER], desktop [--smoke], media {inspect,sample,transcribe}, voice render.\n"
              "State: ~/.aksorsia (override: AKSORSIA_HOME).\n")
    from freehand.cli import main as upstream_main
    return upstream_main() if argv is None else upstream_main(raw)
