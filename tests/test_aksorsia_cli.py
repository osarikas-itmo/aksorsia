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


def test_voice_render_forwards_absolute_paths_and_exit_code(tmp_path, monkeypatch):
    from aksorsia.cli import main
    monkeypatch.setenv('AKSORSIA_HOME', str(tmp_path / 'state'))
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.chdir(tmp_path)
    client = tmp_path / 'voice-studio/studio/production.py'
    client.parent.mkdir(parents=True)
    client.touch()
    seen = []
    def run(command, cwd):
        seen.append((command, cwd))
        return subprocess.CompletedProcess(command, 7)
    monkeypatch.setattr(subprocess, 'run', run)
    assert main(['voice','render','one scene.json','--out','export','--unix','studio.sock']) == 7
    command, cwd = seen[0]
    assert cwd == client.parents[1]
    assert command[1:6] == ['-m','studio.production','--unix',str(tmp_path / 'studio.sock'),'render']
    assert command[6:9] == [str(tmp_path / 'one scene.json'), '--out', str(tmp_path / 'export')]
