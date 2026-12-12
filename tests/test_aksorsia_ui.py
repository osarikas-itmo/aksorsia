"""Aksorsia browser interactions against real Electron Chromium and fake model APIs."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import threading

from browser_ui import click
from fakes import FakeResponses, say
from freehand import server, session
import test_web_e2e as e2e
import test_aksorsia_media as media_tests

chrome_page = e2e.chrome_page
clip = media_tests.clip


def start(tmp_path, page, srv):
    session.save_setting("api_base", srv.url)
    session.set_trust(tmp_path, True)
    httpd, hub = server.make_server(tmp_path, 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    page.navigate(server.address(httpd, hub))
    page.wait_for("Boolean(view.overview && window.aksorsiaStudio)")
    return httpd, hub


def test_3d_head_rotates_and_reduced_motion_is_respected(tmp_path, chrome_page):
    srv = FakeResponses([])
    httpd, hub = start(tmp_path, chrome_page, srv)
    try:
        chrome_page.wait_for("document.querySelectorAll('.welcome-brand .ax-face').length === 12")
        assert chrome_page.eval("document.title.includes('Aksorsia')")
        assert chrome_page.eval("getComputedStyle(document.querySelector('.ax-head-cube')).transformStyle") == "preserve-3d"
        first = chrome_page.eval("getComputedStyle(document.querySelector('.ax-head-cube')).transform")
        chrome_page.wait_for(f"getComputedStyle(document.querySelector('.ax-head-cube')).transform !== {json.dumps(first)}")
        chrome_page.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
        assert chrome_page.eval("getComputedStyle(document.querySelector('.ax-head-cube')).animationName") == "none"
        assert not chrome_page.exceptions
    finally:
        httpd.shutdown(); httpd.server_close(); srv.close()


def test_workstation_pages_and_account_empty_state(tmp_path, chrome_page):
    srv = FakeResponses([])
    httpd, hub = start(tmp_path, chrome_page, srv)
    try:
        click(chrome_page, "#aksorsia-studio")
        chrome_page.wait_for("document.querySelector('#aksorsia-dialog').open")
        assert "Signal QC does not transcribe" in chrome_page.eval("document.querySelector('#aksorsia-dialog').textContent")
        chrome_page.eval("window.aksorsiaStudio.open('profiles')")
        chrome_page.wait_for("document.querySelector('#aksorsia-dialog').textContent.includes('No accounts yet')")
        assert "separate opt-in" in chrome_page.eval("document.querySelector('#aksorsia-dialog').textContent")
        chrome_page.eval("window.aksorsiaStudio.open('resources')")
        chrome_page.wait_for("Boolean(document.querySelector('.ax-metric'))")
        assert len(chrome_page.eval("[...document.querySelectorAll('.ax-metric')].map(n=>n.textContent)")) == 6
        assert not chrome_page.exceptions
    finally:
        httpd.shutdown(); httpd.server_close(); srv.close()


def test_video_attachment_sends_frames_and_plays_inline(tmp_path, clip, chrome_page):
    srv = FakeResponses([[say("Reviewed the timestamped frames. [Video](sample.mp4)")]])
    httpd, hub = start(tmp_path, chrome_page, srv)
    try:
        sid = hub.create(tmp_path).dir.name
        chrome_page.eval(f"void openSession({sid!r})")
        chrome_page.wait_for(f"view.session === {sid!r} && Boolean(view.assetTicket)")
        data = base64.b64encode(clip.read_bytes()).decode()
        chrome_page.eval(f"void window.aksorsiaStudio.attach([new File([Uint8Array.from(atob({data!r}), c=>c.charCodeAt(0))], 'sample.mp4', {{type:'video/mp4'}})])")
        chrome_page.wait_for("view.files.length === 1 && !window.aksorsiaStudio.busy()", timeout=30)
        chrome_page.eval("input.value = 'Review the clip'; void send()")
        chrome_page.wait_for("Boolean(view.state && !view.state.busy && document.querySelector('.say')?.textContent.includes('Reviewed'))", timeout=30)
        content = srv.requests[0]["input"][-1]["content"]
        assert sum(p["type"] == "input_image" for p in content) == 8
        assert not any(p["type"] == "input_audio" for p in content)
        chrome_page.eval(f"previewFile({sid!r}, {str(clip)!r})")
        chrome_page.wait_for("Boolean(document.querySelector('video.aksorsia-player'))")
        chrome_page.wait_for("document.querySelector('video.aksorsia-player').readyState >= 1")
        state = chrome_page.eval("(()=>{const v=document.querySelector('video');return {duration:v.duration,controls:v.controls,autoplay:v.autoplay}})()")
        assert 1.9 <= state["duration"] <= 2.1 and state["controls"] and not state["autoplay"]
        assert not chrome_page.exceptions
        # Screenshot is a local QA artifact, not part of the repository's sources.
        out = Path("dist/previews"); out.mkdir(parents=True, exist_ok=True)
        shot = chrome_page.call("Page.captureScreenshot", {"format": "png"})
        (out / "aksorsia-media-review.png").write_bytes(base64.b64decode(shot["data"]))
    finally:
        httpd.shutdown(); httpd.server_close(); srv.close()


def test_usage_limit_pauses_and_offers_explicit_account_settings(tmp_path, chrome_page):
    srv = FakeResponses([])
    httpd, hub = start(tmp_path, chrome_page, srv)
    try:
        chrome_page.eval("showEvent({type:'turn_end',status:'stopped_usage_limit',summary:'Limit reached'})")
        chrome_page.wait_for("Boolean(document.querySelector('.ax-limit-card'))")
        assert "only if explicitly enabled" in chrome_page.eval("document.querySelector('.ax-limit-card').textContent")
        assert chrome_page.eval("document.querySelector('.ax-limit-card a').href") == "https://chatgpt.com/settings/usage"
        click(chrome_page, ".ax-limit-card button")
        chrome_page.wait_for("document.querySelector('#aksorsia-dialog').open")
        assert not srv.requests
    finally:
        httpd.shutdown(); httpd.server_close(); srv.close()


def test_owned_profile_handoff_can_be_enabled_from_workstation(tmp_path, chrome_page):
    from freehand.runtime import auth
    auth.Store().save({"active": "one", "accounts": {k: {"email": f"{k}@example.invalid", "label": f"Profile {k}",
        "refresh_token": "test-refresh", "plan_usage": True} for k in ("one", "two", "three")}})
    srv = FakeResponses([])
    httpd, hub = start(tmp_path, chrome_page, srv)
    try:
        hub.signin = {"done": True, "error": None, "url": None}
        chrome_page.eval("window.qaOverviewCalls=0; const originalOverview=loadOverview; loadOverview=(...a)=>{window.qaOverviewCalls++;return originalOverview(...a)}; window.aksorsiaStudio.open('profiles')")
        chrome_page.wait_for("document.querySelector('#aksorsia-dialog').textContent.includes('Save handoff policy')")
        assert chrome_page.eval("window.qaOverviewCalls") >= 1
        chrome_page.eval("window.confirm=()=>true; document.querySelectorAll('#aksorsia-dialog input[type=checkbox]').forEach(c=>c.checked=true)")
        chrome_page.eval("[...document.querySelectorAll('#aksorsia-dialog button')].find(b=>b.textContent==='Save handoff policy').click()")
        chrome_page.wait_for("document.querySelector('#aksorsia-dialog').textContent.includes('Official OAuth handoff enabled')")
        assert hub.handoff.config["enabled"] is True and hub.handoff.config["accounts"] == ["one", "two", "three"]
        assert not srv.requests
        out = Path("dist/previews"); out.mkdir(parents=True, exist_ok=True)
        chrome_page.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1,
                                                               "mobile": False})
        shot = chrome_page.call("Page.captureScreenshot", {"format": "png"})
        (out / "aksorsia-accounts.png").write_bytes(base64.b64decode(shot["data"]))
        chrome_page.eval("window.aksorsiaStudio.open('media')")
        chrome_page.wait_for("document.querySelector('#aksorsia-dialog').textContent.includes('Look. Listen.')")
        shot = chrome_page.call("Page.captureScreenshot", {"format": "png"})
        (out / "aksorsia-workstation.png").write_bytes(base64.b64decode(shot["data"]))
        assert not chrome_page.exceptions
    finally:
        httpd.shutdown(); httpd.server_close(); srv.close()
