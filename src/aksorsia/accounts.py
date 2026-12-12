"""Opt-in official OAuth account handoff. No token swapping, quota reset, paid fallback or retry cycle."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import threading
import time
from typing import Any

from freehand import session
from freehand.runtime import auth
from freehand.runtime.agent import plan_signs


class Handoff:
    def __init__(self, hub: Any) -> None:
        self.hub = hub
        self.lock = threading.RLock()
        self.path = auth.home() / "account-handoff.json"
        self.generation = 0
        self.state: dict[str, Any] = {"phase": "idle", "message": "Automatic handoff is off."}
        try:
            self.config = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.config = {"enabled": False, "accounts": [], "blocked": []}
        if not isinstance(self.config, dict):
            self.config = {"enabled": False, "accounts": [], "blocked": []}

    def status(self) -> dict[str, Any]:
        with self.lock:
            return {"config": dict(self.config), "state": dict(self.state),
                    "protocol": "Every handoff completes official OAuth for the selected client_id. Browser interaction may be required.",
                    "disclosure": "Only enable for your own registrations and where your plan/workspace policies permit. "
                    "Existing conversation context is sent under the selected account after authorization. "
                    "Aksorsia does not guarantee that unattended quota-based rotation is permitted by your service terms."}

    def configure(self, data: dict[str, Any]) -> dict[str, Any]:
        enabled, keys = data.get("enabled"), data.get("accounts")
        if type(enabled) is not bool or not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
            raise ValueError("Choose enabled and an ordered account list.")
        keys = list(dict.fromkeys(keys))
        saved = auth.Store().load()["accounts"]
        if len(keys) > 20 or any(k not in saved or not saved[k].get("refresh_token") for k in keys):
            raise ValueError("Use only existing signed-in account registrations.")
        if enabled and (len(keys) < 2 or data.get("acknowledged") is not True):
            raise ValueError("Select at least two owned profiles and acknowledge the authorization/context policy.")
        if self.hub.busy():
            raise ValueError("Stop running tasks before changing the handoff policy.")
        with self.lock:
            self.generation += 1
            blocked = list(self.config.get("blocked") or [])
            self.config = {"enabled": enabled, "accounts": keys, "blocked": blocked}
            session._atomic_write_json(self.path, self.config)
            self.state = {"phase": "idle", "message": "Official OAuth handoff enabled." if enabled else "Automatic handoff is off."}
        return self.status()

    def on_event(self, controller: Any, event: dict[str, Any]) -> None:
        if event.get("type") != "turn_end" or event.get("status") != "stopped_usage_limit":
            return  # Auth failures, network errors, refusals and transient 429s never change accounts.
        if not plan_signs(controller.agent.cfg):
            return
        with self.lock:
            if not self.config.get("enabled") or self.state.get("phase") in ("waiting", "authorizing"):
                return
            exhausted = getattr(controller.agent, "_chatgpt_account", None) or auth.Store().load().get("active")
            keys = self.config.get("accounts") or []
            if exhausted not in keys:
                return
            blocked = list(dict.fromkeys([*(self.config.get("blocked") or []), exhausted]))
            self.config["blocked"] = blocked
            session._atomic_write_json(self.path, self.config)
            order = keys[keys.index(exhausted) + 1:] + keys[:keys.index(exhausted)]
            target = next((key for key in order if key not in blocked), None)
            if target is None:
                self.state = {"phase": "exhausted", "message": "All selected profiles stopped at a usage limit. "
                              "No retry cycle was started. Review usage in ChatGPT settings."}
                return
            generation = self.generation
            self.state = {"phase": "waiting", "target": target, "session": controller.dir.name,
                          "message": "Waiting for the completed turn before official account authorization."}
        threading.Thread(target=self._run, args=(controller, target, generation), daemon=True,
                         name="aksorsia-account-handoff").start()

    @staticmethod
    def transcript_hash(root: Path) -> str:
        digest = hashlib.sha256()
        for name in ("transcript.json", "config.json", "prompt.md"):
            digest.update(name.encode())
            p = root / name
            digest.update(p.read_bytes() if p.exists() else b"missing")
        return digest.hexdigest()

    def _run(self, c: Any, target: str, generation: int) -> None:
        def current() -> bool:
            with self.lock:
                return generation == self.generation and bool(self.config.get("enabled"))
        try:
            worker = c.worker
            if worker and worker is not threading.current_thread():
                worker.join(timeout=30)
            if not current():
                return
            if self.hub.busy():
                raise ValueError("Another task is running; automatic handoff paused.")
            before = self.transcript_hash(c.dir)
            self.hub.sign_in(account_id=target)
            state = self.hub.signin
            with self.lock:
                self.state = {"phase": "authorizing", "target": target, "session": c.dir.name,
                              "message": "Complete official sign-in in the browser. The task resumes only after validation."}
            c.emit({"type": "account_handoff", "url": state.get("url"), "phase": "authorizing"})
            # Hub.sign_in owns the bounded OAuth timeout and token validation; no requests use the target yet.
            deadline = time.monotonic() + 605
            while current() and not state.get("done") and not state.get("error") and time.monotonic() < deadline:
                time.sleep(.1)
            if not current():
                return
            if state.get("error") or not state.get("done"):
                raise ValueError("Official sign-in did not complete; the task remains paused.")
            active = auth.Store().load()
            if active.get("active") != target or not active["accounts"].get(target, {}).get("plan_usage"):
                raise ValueError("The selected registration did not return valid ChatGPT-plan authorization.")
            if self.hub.busy() or before != self.transcript_hash(c.dir):
                raise ValueError("The task changed during authorization; it was not resumed automatically.")
            with self.lock:
                self.state = {"phase": "resuming", "target": target, "session": c.dir.name,
                              "message": "Official authorization completed; continuing the saved task."}
            # Publish idle BEFORE starting a possibly instant next response; do not overwrite a new handoff event.
            with self.lock:
                if not current():
                    return
                self.state = {"phase": "idle", "message": "The task continued under the explicitly selected profile."}
            c.resume_after_limit()
        except Exception as exc:  # noqa: BLE001
            with self.lock:
                if current():
                    self.state = {"phase": "paused", "message": str(exc) or "Account handoff paused."}

    def pending(self) -> bool:
        with self.lock:
            return self.state.get("phase") in ("waiting", "authorizing", "resuming")
