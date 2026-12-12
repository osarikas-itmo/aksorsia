"""Keep the shipped icon, theme lockups and generated desktop artwork in sync, without image dependencies."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

from freehand import server

ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.w3.org/2000/svg}"
PALETTE = ("#FFC42E", "#FF8A2A", "#22C3F3", "#3A78FF", "#FF8A2A",
           "#FF4A4A", "#FF4D8D", "#7A4DFF", "#3A78FF")


def svg(name):
    return ET.parse(ROOT / name).getroot()


def colors(root):
    return tuple(g.find(NS + "stop").get("stop-color") for g in root.iter(NS + "radialGradient"))


def test_supplied_aksorsia_mark_is_preserved_in_favicon_and_navigation():
    supplied = (ROOT / "assets/brand/supplied/aksorsia.svg").read_bytes()
    assert (ROOT / "src/freehand/web/favicon.svg").read_bytes() == supplied
    assert (ROOT / "src/freehand/web/aksorsia-mark.svg").read_bytes() == supplied
    assert {p.get("fill") for p in svg("src/freehand/web/favicon.svg").iter(NS + "path")} == {
        "#18393D", "#1CD681", "#9CDF3B"}
    for theme in ("light", "dark"):
        logo = svg(f"src/freehand/web/logo-on-{theme}.svg")
        assert "Aksorsia" in "".join(logo.itertext())


def test_desktop_rasters_are_current_and_have_the_expected_canvas():
    manifest = json.loads((ROOT / "desktop/build/icons.json").read_text())
    outputs = {"desktop/build/icon.png", "desktop/build/icon-mac.png"}
    assert set(manifest["sha256"]) == outputs | {"src/freehand/web/favicon.svg"}
    assert manifest["size"] == 512 and manifest["mac_tile"] == 512
    for name, digest in manifest["sha256"].items():
        data = (ROOT / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest, f"Regenerate desktop icons: {name} has changed"
        if name in outputs:
            assert data[:8] == b"\x89PNG\r\n\x1a\n"
            assert data[12:16] == b"IHDR"
            assert struct.unpack(">IIBB", data[16:26]) == (512, 512, 8, 6)


def test_desktop_packages_use_the_current_icons():
    build = json.loads((ROOT / "desktop/package.json").read_text())["build"]
    assert build["mac"]["icon"] == "build/icon-mac.png"
    assert build["linux"]["icon"] == "build/icon.png"
    assert {"build/icon.png", "build/icon-mac.png"} <= set(build["files"])


def test_web_serves_the_same_brand_assets_that_ship_on_disk():
    for name in ("favicon.svg", "logo-on-light.svg", "logo-on-dark.svg"):
        data, content_type = server.STATIC["/" + name]
        assert content_type == "image/svg+xml"
        assert data == (ROOT / "src/freehand/web" / name).read_bytes()


def test_readme_documents_own_brand_and_preserves_upstream_readme():
    readme = (ROOT / "README.md").read_text()
    assert readme.startswith("# Aksorsia") and "Osarikas" in readme
    assert "docs/UPSTREAM_README.md" in readme
    assert "# Freehand" in (ROOT / "docs/UPSTREAM_README.md").read_text()


def test_3d_head_uses_real_skin_faces_and_reduced_motion():
    for face in ("front", "back", "left", "right", "top", "bottom"):
        for layer in ("base", "hat"):
            data = (ROOT / f"src/freehand/web/head-{face}-{layer}.png").read_bytes()
            assert data[:8] == b"\x89PNG\r\n\x1a\n"
            assert struct.unpack(">II", data[16:24]) == (8, 8)
    css = (ROOT / "src/freehand/web/aksorsia.css").read_text()
    assert "preserve-3d" in css and "prefers-reduced-motion" in css and "ax-head-turn" in css
