/* Workstation controls are user actions, not autonomous agent policy. No dependencies or secret browser storage. */
(() => {
  "use strict";
  const dialog = el("dialog");
  dialog.id = "aksorsia-dialog";
  dialog.setAttribute("aria-label", "Aksorsia Workstation");
  document.body.append(dialog);
  const sidebarBrand = document.querySelector(".brand .logo");
  if (sidebarBrand) {
    const mark = el("img", "ax-app-mark"); mark.src = "/aksorsia-mark.svg"; mark.alt = "";
    sidebarBrand.replaceChildren(mark, el("span", "ax-wordmark", "Aksorsia"));
  }
  let page = "media", timer = null, uploading = false, report = null, refreshedAccount = null;
  const heading = el("header", "ax-heading");
  const head = aksorsiaHead();
  const words = el("div");
  words.append(el("h2", "", "Workstation"), el("p", "", "Aksorsia · by Osarikas"));
  const close = el("button", "btn", "Close"); close.type = "button"; close.onclick = () => dialog.close();
  heading.append(head, words, close);
  const tabs = el("nav", "ax-tabs"); tabs.setAttribute("aria-label", "Workstation pages");
  const body = el("section", "ax-body");
  const status = el("div", "ax-status"); status.setAttribute("role", "status");
  dialog.append(heading, tabs, body);
  dialog.addEventListener("close", () => { clearTimeout(timer); timer = null; });
  dialog.addEventListener("click", e => { if (e.target === dialog) {
    const r = dialog.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close();
  } });
  const error = (e) => { status.textContent = e.message || String(e); status.className = "ax-error"; };
  const btn = (label, action) => { const b = el("button", "btn", label); b.type = "button";
    b.onclick = () => Promise.resolve().then(action).catch(error); return b; };
  const info = text => el("div", "ax-info", text);
  const bytes = n => Number.isFinite(n) ? `${(n / 1073741824).toFixed(2)} GiB` : "Unavailable";
  function drawTabs() {
    tabs.replaceChildren(...[["media", "Media lab"], ["profiles", "ChatGPT accounts"], ["resources", "Resources"]]
      .map(([id, label]) => { const b = btn(label, () => { page = id; return draw(); });
        b.setAttribute("aria-selected", String(page === id)); return b; }));
  }
  async function draw() {
    clearTimeout(timer); drawTabs(); body.replaceChildren(); status.textContent = ""; status.className = "ax-status";
    if (page === "media") drawMedia();
    if (page === "profiles") await drawProfiles();
    if (page === "resources") await drawResources();
    body.append(status);
  }
  function drawMedia() {
    body.append(el("h3", "", "Look. Listen. Check the result."),
      el("p", "", "Inspect a local clip, attach timestamped frames to chat, and review generated files in place."),
      info("ChatGPT plan: local FFmpeg analysis + image understanding. Native audio/video is not supported by "
        + "subscription authorization. Signal QC does not transcribe speech or understand sound."));
    const settings = el("div", "ax-row");
    for (const [id, label, value, min, max] of [["ax-start", "Start, s", 0, 0, 604800],
      ["ax-duration", "Duration, s", 30, .02, 120], ["ax-frames", "Frames", 8, 1, 24]]) {
      const l = el("label", "", label + " "); const input = el("input");
      Object.assign(input, { id, type: "number", value, min, max, step: id === "ax-frames" ? "1" : ".1" });
      l.append(input); settings.append(l);
    }
    body.append(settings);
    const file = el("input"); file.type = "file"; file.multiple = true;
    file.accept = ".mp4,.webm,.mov,.mkv,.m4v,.ogv,.wav,.mp3,.m4a,.ogg,.flac,.aac,.opus"; file.hidden = true;
    file.addEventListener("change", () => { void attachMedia([...file.files]); file.value = ""; });
    const local = el("input"); local.type = "text"; local.placeholder = "Path inside the current project";
    local.setAttribute("aria-label", "Project-local media path");
    body.append(el("div", "ax-row"));
    body.lastChild.append(btn("Choose audio / video", () => file.click()), file);
    const row = el("div", "ax-row");
    row.append(local, btn("Inspect project file", async () => {
      if (!local.value.trim()) throw new Error("Enter a local file path.");
      if (!(await ensureSession())) return;
      await prepare({ path: local.value.trim(), name: local.value.split("/").at(-1) });
    })); body.append(row);
    body.append(info("Browser uploads: 24 MiB. Project-local files: 256 MiB. One decoder job, two CPU threads. "
      + "Only the selected interval is sampled. Nothing is sent to a model until you send the message."));
    if (report) {
      const pre = el("pre", "ax-report"); pre.textContent = JSON.stringify(report.summary, null, 2); body.append(pre);
      body.append(btn("Play last attachment", () => { dialog.close(); previewFile(view.session, report.path); }));
    }
  }
  function options() { return { mode: "local", start: Number($("ax-start")?.value || 0),
    duration: Number($("ax-duration")?.value || 30), frames: Number($("ax-frames")?.value || 8) }; }
  async function prepare(data) {
    const sid = view.session;
    status.textContent = "Decoding locally…";
    const prepared = await api(`/api/sessions/${sid}/media-prepare`, { ...options(), ...data });
    if (view.session !== sid) throw new Error("Conversation changed. Reattach the clip in the intended conversation.");
    view.files.push(prepared); report = prepared; drawThumbs(); saveDrafts();
    status.textContent = `Attached ${prepared.name} · local analysis. Send the message to let the agent inspect it.`;
    toast("Media attached with local analysis");
    return prepared;
  }
  async function attachMedia(files) {
    if (uploading) { toast("Wait for the current media attachment to finish"); return; }
    uploading = true;
    try {
      if (!(await ensureSession())) return;
      for (const file of files) {
        if (file.size > 24 * 1024 * 1024) throw new Error("Upload limit: 24 MiB. Use a project-local path instead.");
        const data = await new Promise((resolve, reject) => {
          const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(",")[1]);
          reader.onerror = () => reject(new Error("Could not read the file")); reader.readAsDataURL(file);
        });
        await prepare({ name: file.name, data });
      }
    } catch (e) { error(e); toast(e.message); }
    finally { uploading = false; }
  }
  async function drawProfiles() {
    const data = await api("/api/aksorsia/profiles");
    if (page !== "profiles" || !dialog.open) return;
    if (data.signin?.done && data.active && refreshedAccount !== data.active) {
      refreshedAccount = data.active;
      await loadOverview();
      if (!view.session) log.replaceChildren(welcome(true));
    }
    body.append(el("h3", "", "Your accounts, explicitly selected"), info(data.switch_note),
      btn("Add a ChatGPT account", () => authorize({ action: "add" })));
    if (!data.accounts.length) body.append(el("p", "", "No accounts yet. Sign in using the official browser flow."));
    for (const a of data.accounts) {
      const card = el("div", "ax-profile" + (a.active ? " active" : ""));
      card.append(el("strong", "", a.label + (a.active ? " · Active" : "")),
        el("small", "", `${a.email || "ChatGPT account"} · ${a.connected ? "Signed in" : "Needs sign-in"}`));
      if (a.local_usage) card.append(el("p", "", `Aksorsia only · ${a.local_usage.model_calls} calls · `
        + `${a.local_usage.input_tokens.toLocaleString()} input / ${a.local_usage.output_tokens.toLocaleString()} output tokens`));
      const label = el("input"); label.value = a.label; label.maxLength = 60;
      label.setAttribute("aria-label", "Account label");
      const row = el("div", "ax-row"); row.append(label,
        btn("Save label", async () => { await api("/api/aksorsia/profiles", { action: "label", id: a.id, label: label.value });
          await draw(); }), btn(a.active ? "Reauthorize" : "Use this account", () => authorize({ action: "select", id: a.id })));
      card.append(row); body.append(card);
    }
    const usage = el("a", "btn", "Open ChatGPT usage settings");
    usage.href = data.usage_url; usage.target = "_blank"; usage.rel = "noopener noreferrer";
    body.append(info(data.quota_note), usage);
    const handoff = data.handoff;
    if (handoff) {
      body.append(el("h3", "", "Automatic OAuth handoff · opt-in"), info(handoff.protocol), info(handoff.disclosure));
      const enabled = el("input"); enabled.type = "checkbox"; enabled.checked = Boolean(handoff.config.enabled);
      const flag = el("label", "ax-row"); flag.append(enabled, document.createTextNode("Continue through selected profiles after a hard plan limit"));
      body.append(flag);
      const checks = [];
      for (const a of data.accounts) {
        const check = el("input"); check.type = "checkbox"; check.checked = (handoff.config.accounts || []).includes(a.id);
        check.disabled = !a.connected;
        const label = el("label", "ax-row"); label.append(check, document.createTextNode(a.label)); body.append(label);
        checks.push([a.id, check]);
      }
      body.append(btn("Save handoff policy", async () => {
        if (enabled.checked && !window.confirm("Enable official OAuth handoff for your selected owned profiles? "
          + "Existing context may be sent under them. Browser approval can be required. Use only if your plan/workspace policies permit.")) return;
        await api("/api/aksorsia/profiles", { action: "handoff", enabled: enabled.checked,
          accounts: checks.filter(([, check]) => check.checked).map(([id]) => id), acknowledged: enabled.checked });
        await draw();
      }));
      body.append(info(handoff.state.message));
      if ((handoff.config.blocked || []).length) body.append(info(
        `${handoff.config.blocked.length} profile(s) reached a hard limit and will not be retried automatically. Review ChatGPT usage settings.`));
      if (["waiting", "authorizing", "resuming"].includes(handoff.state.phase))
        timer = setTimeout(() => { if (dialog.open && page === "profiles") void draw().catch(error); }, 2000);
    }
    if (data.signin?.error) status.textContent = data.signin.error;
    if (data.signin?.url && !data.signin?.done && !data.signin?.error) {
      const link = el("a", "btn", "Continue official sign-in"); link.href = data.signin.url;
      link.target = "_blank"; link.rel = "noopener noreferrer"; body.append(link);
      status.textContent = "Finish authentication in your browser. The previous account stays active until completion.";
      timer = setTimeout(() => { if (dialog.open && page === "profiles") void draw().catch(error); }, 2000);
    }
  }
  async function authorize(data) {
    if (data.action === "select" && view.session && !window.confirm(
      "Switching accounts does not create a new conversation. If you continue this conversation afterwards, "
      + "its existing context will be sent using the selected account. Continue to official sign-in?")) return;
    const answer = await api("/api/aksorsia/profiles", data);
    if (answer.signin?.url) {
      if (desktop?.openExternal) desktop.openExternal(answer.signin.url);
      else window.open(answer.signin.url, "_blank", "noopener,noreferrer");
    }
    await draw();
  }
  async function drawResources() {
    const data = await api("/api/aksorsia/resources");
    if (page !== "resources" || !dialog.open) return;
    body.append(el("h3", "", `System pulse · Aksorsia ${data.version}`));
    const grid = el("div", "ax-grid");
    for (const [label, value] of [["Available RAM", bytes(data.memory.MemAvailable)],
      ["Service RSS", bytes(data.service_rss)], ["Load average · 1m", data.load_average?.[0]?.toFixed(2) || "—"],
      ["Running agent turns", data.active_turns], ["Free storage", bytes(data.disk_free)],
      ["Media tools", data.ffmpeg && data.ffprobe ? "Ready" : "Missing"]]) {
      const card = el("div", "ax-card"); card.append(el("h4", "", label), el("div", "ax-metric", value)); grid.append(card);
    }
    body.append(grid, info(data.note), el("h3", "", "Local studio connections"));
    for (const i of data.integrations) body.append(el("p", "", `${i.available ? "●" : "○"} ${i.name} · read-only discovery`));
    body.append(info("No TTS/ASR models are started automatically. On 16 GiB RAM, unload speech generation before "
      + "running local ASR. Skills provide the integration commands."), btn("Refresh", draw));
    timer = setTimeout(() => { if (dialog.open && page === "resources" && !document.hidden) void draw().catch(error); }, 5000);
  }
  $("aksorsia-studio").addEventListener("click", () => { dialog.showModal(); void draw().catch(error); });
  window.aksorsiaStudio = { attach: attachMedia, open: (id = "media") => {
    page = id; if (!dialog.open) dialog.showModal(); void draw().catch(error);
  }, busy: () => uploading };
})();
document.addEventListener("visibilitychange", () => document.body.classList.toggle("ax-inactive", document.hidden));
