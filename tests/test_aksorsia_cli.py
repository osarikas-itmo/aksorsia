from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def test_aksorsia_isolates_home_and_never_uses_freehand_override(tmp_path):
    root = Path(__file__).resolve().parents[1]
    own = tmp_path / "aksorsia"
    upstream = tmp_path / "freehand"
    env = dict(os.environ, AKSORSIA_HOME=str(own), FREEHAND_HOME=str(upstream), PYTHONPATH=str(root / "src"))
    code = "from aksorsia.cli import bootstrap; bootstrap(); from freehand.runtime import auth; print(auth.home())"
    result = subprocess.run([sys.executable, "-c", code], env=env, text=True, capture_output=True, check=True)
    assert result.stdout.strip() == str(own)
    assert not upstream.exists()
    assert own.stat().st_mode & 0o077 == 0


def test_aksorsia_update_does_not_run_upstream_installer(tmp_path):
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, AKSORSIA_HOME=str(tmp_path / "own"), PYTHONPATH=str(root / "src"))
    result = subprocess.run([sys.executable, "-m", "aksorsia", "update"], env=env,
                            text=True, capture_output=True, check=True)
    assert "No upstream binary" in result.stdout or "no upstream binary" in result.stdout


def test_bundled_skills_are_available_without_user_symlinks(tmp_path, monkeypatch):
    from freehand import session
    monkeypatch.setenv("AKSORSIA_APP", "1")
    names = {skill["name"] for skill in session.skills(tmp_path, project=False)}
    assert {"media-review", "zero-frame"} <= names
