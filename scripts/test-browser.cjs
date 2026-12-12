// Offline test adapter: upstream's CDP tests can use the installed Electron Chromium engine.
const { app, BrowserWindow } = require('electron');
const dir = process.argv.find(a => a.startsWith('--user-data-dir='))?.split('=').slice(1).join('=');
if (dir) app.setPath('userData', dir);
app.whenReady().then(() => {
  const win = new BrowserWindow({ show: false, width: 1280, height: 860,
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false } });
  win.loadURL('about:blank');
});
