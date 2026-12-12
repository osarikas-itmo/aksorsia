#!/usr/bin/env bash
# Installs only Aksorsia launchers. Never changes the existing FreeHand uv tool.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
ROOT="$PWD"
if [[ ! -x "$ROOT/.venv/bin/aksorsia" ]]; then
  echo 'Run uv sync first.' >&2; exit 1
fi
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/512x512/apps"
if [[ -e "$HOME/.local/bin/aksorsia" && ! -L "$HOME/.local/bin/aksorsia" ]]; then
  echo 'Existing aksorsia command is not a symlink; refusing to overwrite it.' >&2; exit 1
fi
ln -sfn "$ROOT/.venv/bin/aksorsia" "$HOME/.local/bin/aksorsia"
install -m 644 "$ROOT/src/freehand/web/aksorsia-icon.png" "$HOME/.local/share/icons/hicolor/512x512/apps/aksorsia.png"
# Desktop entry quoting differs from shell quoting; escape reserved characters, including percent field codes.
AKSORSIA_ROOT="$ROOT" python - <<'PY'
import os
from pathlib import Path
root=os.environ['AKSORSIA_ROOT']
exe=(root+'/.venv/bin/aksorsia').replace('\\','\\\\').replace('"','\\"').replace('`','\\`').replace('$','\\$').replace('%','%%')
p=Path.home()/'.local/share/applications/aksorsia.desktop'
p.write_text('[Desktop Entry]\nType=Application\nName=Aksorsia\nGenericName=AI Workstation\n'
             'Comment=Code, motion and sound — by Osarikas\nExec="'+exe+'" desktop\nIcon=aksorsia\n'
             'Terminal=false\nCategories=Development;AudioVideo;Graphics;\nStartupWMClass=Aksorsia\n'
             'Keywords=AI;Code;Animation;Osarikas;\n')
p.chmod(0o644)
PY
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" || true
printf 'Installed Aksorsia CLI and menu entry from %s\n' "$ROOT"
# Own skill directory only. Never write into ~/.agents, ~/.codex or existing projects.
mkdir -p "$HOME/.aksorsia/skills"
for skill in media-review zero-frame; do
  if [[ ! -e "$HOME/.aksorsia/skills/$skill" && ! -L "$HOME/.aksorsia/skills/$skill" ]]; then
    ln -s "$ROOT/src/aksorsia/skills/$skill" "$HOME/.aksorsia/skills/$skill"
  fi
done
chmod 700 "$HOME/.aksorsia"
