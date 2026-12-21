// Updates from GitHub Releases.
//
// Installed on Windows (the setup.exe version): new versions download in the background and
// install when you restart the app (or the next time it quits). electron-updater reads the
// latest.yml the build attaches to each release and only fetches the parts that changed.
//
// Mac and the unzip-and-run Windows version can't replace themselves (macOS only allows that
// for apps signed with an Apple developer account), so there it just says a new version is
// out and opens its download page.
//
// For tests, LD_UPDATE_FEED=<url> points the updater at a local folder served over HTTP.

const { net, shell } = require("electron");
const fs = require("fs");
const path = require("path");

const OWNER = "heelo1909";
const REPO = "speech-to-text";
const RELEASES_PAGE = `https://github.com/${OWNER}/${REPO}/releases/latest`;
const LATEST_API = `https://api.github.com/repos/${OWNER}/${REPO}/releases/latest`;
const EVERY = 6 * 60 * 60 * 1000;          // check every 6 hours while running
const FIRST_CHECK = 20 * 1000;             // and 20 s after starting

/** a > b for versions like "1.10.2" (ignores a leading v and anything after a dash). */
function newer(a, b) {
  const parts = (v) => String(v).replace(/^v/, "").split("-")[0].split(".").map((n) => parseInt(n, 10) || 0);
  const x = parts(a), y = parts(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  }
  return false;
}

class Updater {
  constructor(app, onStatus) {
    this.app = app;
    this.onStatus = onStatus;
    this.status = { state: "idle", current: app.getVersion() };
    this.timer = null;
    this.firstTimer = null;
    this.feed = process.env.LD_UPDATE_FEED || "";
    this.auto = null;
  }

  /** Can this copy replace itself? Only the installed Windows app (it has an uninstaller). */
  get canInstall() {
    if (this.feed) return true;
    if (!this.app.isPackaged || process.platform !== "win32") return false;
    const dir = path.dirname(process.execPath);
    return fs.readdirSync(dir).some((f) => /^Uninstall .*\.exe$/i.test(f));
  }

  set(status) {
    this.status = { current: this.app.getVersion(), ...status };
    this.onStatus(this.status);
  }

  start(enabled) {
    if (!this.app.isPackaged && !this.feed) {
      this.set({ state: "dev", words: "Updates work in the installed app, not when running from source." });
      return;
    }
    if (this.canInstall) this.setUpAuto();
    this.setEnabled(enabled);
  }

  setEnabled(enabled) {
    clearTimeout(this.firstTimer);
    clearInterval(this.timer);
    if (!enabled || this.status.state === "dev") return;
    this.firstTimer = setTimeout(() => this.check(false), FIRST_CHECK);
    this.timer = setInterval(() => this.check(false), EVERY);
  }

  setUpAuto() {
    const { autoUpdater } = require("electron-updater");
    autoUpdater.autoDownload = true;
    autoUpdater.autoInstallOnAppQuit = true;
    autoUpdater.logger = null;
    if (this.feed) {
      autoUpdater.forceDevUpdateConfig = true;
      autoUpdater.setFeedURL({ provider: "generic", url: this.feed });
    }
    autoUpdater.on("checking-for-update", () => this.set({ state: "checking", words: "Checking for updates…" }));
    autoUpdater.on("update-not-available", () => this.set({ state: "none", words: "You have the latest version." }));
    autoUpdater.on("update-available", (info) =>
      this.set({ state: "downloading", version: info.version, percent: 0, words: `Downloading ${info.version}…` }));
    autoUpdater.on("download-progress", (p) =>
      this.set({ state: "downloading", version: this.status.version, percent: Math.round(p.percent),
                 words: `Downloading ${this.status.version}: ${Math.round(p.percent)}%` }));
    autoUpdater.on("update-downloaded", (info) =>
      this.set({ state: "ready", version: info.version,
                 words: `Version ${info.version} is ready. It installs when you restart the app.` }));
    autoUpdater.on("error", (err) =>
      this.set({ state: "error", words: `Couldn't check for updates (${String(err?.message || err).split("\n")[0]}).` }));
    this.auto = autoUpdater;
  }

  async check(manual) {
    if (this.status.state === "dev" || this.status.state === "downloading" || this.status.state === "ready") return;
    if (this.auto) {
      try { await this.auto.checkForUpdates(); } catch { /* reported through the error event */ }
      return;
    }
    // Can't install by itself: just compare with the newest release on GitHub.
    this.set({ state: "checking", words: "Checking for updates…" });
    try {
      const res = await net.fetch(LATEST_API, { headers: { "User-Agent": "LocalDictation", Accept: "application/vnd.github+json" } });
      if (!res.ok) throw new Error(`GitHub answered ${res.status}`);
      const latest = (await res.json()).tag_name;
      if (newer(latest, this.app.getVersion())) {
        this.set({ state: "manual", version: latest.replace(/^v/, ""),
                   words: `Version ${latest.replace(/^v/, "")} is out. Download it from GitHub to update.` });
      } else {
        this.set({ state: "none", words: "You have the latest version." });
      }
    } catch (err) {
      this.set({ state: manual ? "error" : "idle",
                 words: manual ? `Couldn't check for updates (${err.message}).` : "" });
    }
  }

  get ready() { return this.status.state === "ready"; }

  /** Install the downloaded update now (the caller stops the engine first). */
  install() {
    if (this.auto && this.ready) this.auto.quitAndInstall(true, true);
  }

  /** Install on the way out, without starting the app again. */
  installOnQuit() {
    if (this.auto && this.ready) this.auto.quitAndInstall(true, false);
  }

  openPage() { shell.openExternal(RELEASES_PAGE); }
}

module.exports = { Updater, newer };
