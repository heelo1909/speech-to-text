// Local Dictation's desktop shell: the main window, the talk box, the tray, and the Python
// speech engine underneath. The engine does the listening and typing; this process decides
// what to show, and remembers the latest state so a window can redraw at any time.

const { app, BrowserWindow, Tray, Menu, ipcMain, screen, nativeImage, clipboard, shell } = require("electron");
const path = require("path");
const os = require("os");
const { Engine } = require("./engine.cjs");
const { Updater } = require("./updater.cjs");
const CAPTURE = process.env.LD_CAPTURE || "";        // test screenshots (see capture.cjs)
let captured = false;

const UI = path.join(__dirname, "..", "dist-ui");
const ASSETS = app.isPackaged ? path.join(process.resourcesPath, "assets") : path.join(__dirname, "..", "..", "assets");
const IS_MAC = process.platform === "darwin";
const START_HIDDEN = process.argv.includes("--tray");
const TALK = { width: 360, height: 44, marginBottom: 20 };
const MAX_HISTORY = 200;

let mainWin = null;
let talkWin = null;
let tray = null;
let engine = null;
let updater = null;
let quitting = false;
let talkMode = "hidden";

// The latest of everything, so a window that opens (or reloads) late can catch up.
const snap = {
  hello: null, cfg: null, state: { state: "loading", detail: "Starting the speech engine" },
  grammar: { state: "off", words: "Off" }, game: "", history: [], startup: false, notes: [],
  update: { state: "idle", current: app.getVersion() },
};

// Tests run a second copy next to yours: give it its own profile so the one-copy-at-a-time
// rule below doesn't hand it straight over to the running app.
if (process.env.LD_USER_DATA) app.setPath("userData", process.env.LD_USER_DATA);

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => showMain());
  app.whenReady().then(start);
}

function start() {
  if (IS_MAC) app.dock?.setIcon(path.join(ASSETS, "app.png"));
  snap.startup = app.getLoginItemSettings().openAtLogin;
  createTalkWindow();
  createTray();
  if (!START_HIDDEN) showMain();

  updater = new Updater(app, (status) => {
    snap.update = status;
    if (process.env.LD_UPDATE_LOG) {                        // update test: report and stop at "ready"
      require("fs").appendFileSync(process.env.LD_UPDATE_LOG, JSON.stringify(status) + "\n");
      if (status.state === "ready" && process.env.LD_UPDATE_TEST_QUIT) setTimeout(() => app.exit(0), 500);
    }
    mainWin?.webContents.send("engine", { type: "update", ...status });
    updateTray();
  });

  engine = new Engine(app);
  engine.on("message", onEngine);
  engine.start();
  // Updates normally start once the engine reports the settings (which say whether to check).
  // If the engine never does (it's broken), check anyway: the fix may be the next version.
  setTimeout(() => { if (snap.update.state === "idle") updater.start(true); }, 30 * 1000);
}

// ---------------------------------------------------------------- engine events

function onEngine(msg) {
  switch (msg.type) {
    case "hello":
      snap.hello = msg;
      snap.cfg = msg.cfg;
      snap.notes = msg.notes || [];
      if (snap.update.state === "idle") updater?.start(msg.cfg.check_updates !== false);
      else updater?.setEnabled(msg.cfg.check_updates !== false);   // already started by the fallback
      break;
    case "notes":
      snap.notes = msg.notes;
      break;
    case "saved":
      if (msg.cfg.check_updates !== snap.cfg?.check_updates) updater?.setEnabled(msg.cfg.check_updates !== false);
      snap.cfg = msg.cfg;
      if (!snap.cfg.show_talk_box) talk({ type: "dismiss" });
      break;
    case "state":
      snap.state = { state: msg.state, detail: msg.detail };
      onState(msg.state, msg.detail);
      updateTray();
      if (CAPTURE && !captured && msg.state === "ready") { captured = true; runCapture(); }
      if (process.env.LD_TALK_DEMO && !captured && msg.state === "ready") { captured = true; talkDemo(); }
      break;
    case "grammar":
      snap.grammar = { state: msg.state, words: msg.words };
      break;
    case "game":
      snap.game = msg.name;
      break;
    case "level":
      talk(msg);
      break;
    case "partial":
      talk(msg);
      break;
    case "dictated":
      snap.history = [msg.entry, ...snap.history].slice(0, MAX_HISTORY);
      talk({ type: "done", text: msg.entry.text, note: Boolean(msg.entry.note) });
      break;
  }
  mainWin?.webContents.send("engine", msg);
}

function onState(state, detail) {
  if (!snap.cfg?.show_talk_box) return;
  if (state === "listening") {
    const key = snap.hello?.keyNames?.[snap.cfg.hotkey] || snap.cfg.hotkey;
    const note = detail.startsWith("Note");
    const hint = note ? `${detail} · tap ${key}`
               : detail.startsWith("Hands-free") ? `Hands-free · tap ${key}` : "Listening";
    showTalk({ type: "begin", hint, note });
  } else if (state === "transcribing") {
    talk({ type: "transcribing" });
  } else if (state === "ready" && (talkMode === "listening" || talkMode === "transcribing")) {
    talk({ type: "cancel" });                 // the key was only tapped
  } else if (state === "error" && snap.hello) {
    showTalk({ type: "error", text: detail });
  }
}

// ----------------------------------------------------------------- main window

function showMain() {
  if (mainWin) {
    if (mainWin.isMinimized()) mainWin.restore();
    mainWin.show();
    mainWin.focus();
    return;
  }
  mainWin = new BrowserWindow({
    width: 880, height: 820, minWidth: 640, minHeight: 620,
    title: "Local Dictation", backgroundColor: "#0B1230", show: false,
    icon: path.join(ASSETS, IS_MAC ? "app.png" : "app.ico"),
    titleBarStyle: IS_MAC ? "hiddenInset" : "default",
    autoHideMenuBar: true,
    webPreferences: { preload: path.join(__dirname, "preload.cjs"), contextIsolation: true, sandbox: true },
  });
  mainWin.removeMenu();
  mainWin.loadFile(path.join(UI, "index.html"));
  mainWin.once("ready-to-show", () => mainWin.show());
  // Closing the window keeps dictation running in the tray / menu bar.
  mainWin.on("close", (e) => {
    if (!quitting) {
      e.preventDefault();
      mainWin.hide();
    }
  });
  mainWin.on("closed", () => { mainWin = null; });
}

// -------------------------------------------------------------------- talk box

function createTalkWindow() {
  talkWin = new BrowserWindow({
    width: TALK.width, height: TALK.height, show: false, frame: false, transparent: true,
    resizable: false, movable: false, minimizable: false, maximizable: false, fullscreenable: false,
    skipTaskbar: true, hasShadow: false, alwaysOnTop: true,
    focusable: false,                         // never takes keyboard focus from your app
    backgroundColor: "#00000000",
    ...(IS_MAC ? { vibrancy: "hud", visualEffectState: "active" } : {}),
    webPreferences: { preload: path.join(__dirname, "preload.cjs"), contextIsolation: true, sandbox: true },
  });
  talkWin.setIgnoreMouseEvents(true);         // clicks go straight through to what's under it
  talkWin.setAlwaysOnTop(true, "screen-saver");
  if (IS_MAC) talkWin.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  talkWin.loadFile(path.join(UI, "talkbox.html"));
}

function placeTalk() {
  const area = screen.getDisplayNearestPoint(screen.getCursorScreenPoint()).workArea;
  talkWin.setBounds({
    x: Math.round(area.x + (area.width - TALK.width) / 2),
    y: Math.round(area.y + area.height - TALK.height - TALK.marginBottom),
    width: TALK.width, height: TALK.height,
  });
}

function showTalk(msg) {
  if (!talkWin) return;
  placeTalk();
  if (!talkWin.isVisible()) talkWin.showInactive();
  talk(msg);
}

function talk(msg) {
  if (!talkWin) return;
  if (msg.type === "begin") talkMode = "listening";
  else if (msg.type === "transcribing") talkMode = "transcribing";
  else if (["done", "error", "cancel", "dismiss"].includes(msg.type)) talkMode = msg.type;
  if (msg.type === "level" && talkMode !== "listening") return;
  talkWin.webContents.send("talk", msg);
}

// ------------------------------------------------------------------------ tray

const TRAY_STATES = ["loading", "ready", "listening", "transcribing", "error"];

function trayImage(state) {
  const name = TRAY_STATES.includes(state) ? state : "loading";
  const img = nativeImage.createFromPath(path.join(ASSETS, "tray", `${name}.png`));
  return img.isEmpty() ? nativeImage.createFromPath(path.join(ASSETS, "app.png")).resize({ width: 16 }) : img;
}

function createTray() {
  tray = new Tray(trayImage("loading"));
  tray.on("click", () => showMain());
  updateTray();
}

function updateTray() {
  if (!tray) return;
  const { state, detail } = snap.state;
  tray.setImage(trayImage(state));
  const words = { loading: "loading", listening: "listening", transcribing: "transcribing", error: "needs attention" };
  tray.setToolTip(`Local Dictation: ${state === "ready" ? detail : words[state] || state}`);
  const update = snap.update || {};
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open Local Dictation", click: showMain },
    ...(update.state === "ready" ? [{ label: `Restart to update to ${update.version}`, click: () => installUpdate() }] : []),
    ...(update.state === "manual" ? [{ label: `Download version ${update.version}`, click: () => updater.openPage() }] : []),
    { label: IS_MAC ? "Open at login" : "Start with Windows", type: "checkbox", checked: snap.startup,
      click: (item) => setStartup(item.checked) },
    { type: "separator" },
    { label: "Quit", click: quit },
  ]));
}

function setStartup(on) {
  const settings = { openAtLogin: on, args: ["--tray"] };
  if (!app.isPackaged) settings.args = [path.resolve(__dirname, ".."), "--tray"];
  app.setLoginItemSettings(settings);
  snap.startup = app.getLoginItemSettings().openAtLogin;
  updateTray();
  mainWin?.webContents.send("engine", { type: "startup", on: snap.startup });
  return snap.startup;
}

// --------------------------------------------------------------------- IPC

ipcMain.handle("snapshot", () => snap);
ipcMain.on("update-check", () => updater?.check(true));
ipcMain.on("update-install", () => installUpdate());
ipcMain.on("update-open", () => updater?.openPage());
ipcMain.handle("set-startup", (_e, on) => setStartup(Boolean(on)));
ipcMain.on("engine-cmd", (_e, message) => engine?.send(message));
ipcMain.on("clear-history", () => { snap.history = []; });
ipcMain.on("copy", (_e, text) => clipboard.writeText(String(text)));
ipcMain.on("talk-hidden", () => { if (talkMode !== "listening" && talkMode !== "transcribing") talkWin?.hide(); });
ipcMain.on("open-log", () => {
  const data = process.env.LOCALDICTATION_HOME
    || (IS_MAC ? path.join(os.homedir(), "Library", "Application Support", "LocalDictation")
               : path.join(process.env.LOCALAPPDATA || os.homedir(), "LocalDictation"));
  shell.openPath(path.join(app.isPackaged ? data : path.resolve(__dirname, "..", "..", "data"), "dictate.log"));
});

// ------------------------------------------------------------- test capture

function runCapture() {
  const now = Date.now() / 1000;
  const samples = [
    ["Running five minutes late, save me a seat near the window.", "discord", 0.27],
    ["Remind me to push the build before Friday and update the readme with the new hotkey.", "code", 0.41],
    ["Can you send me the notes from today's class?", "chrome", 0.23],
  ];
  require("./capture.cjs").capture({
    dir: CAPTURE, mainWin, talkWin, quit,
    sendTalk: talk, showTalk,
    injectHistory: () => {
      [0.31, 0.19, 0.26, 0.34, 0.22, 0.29, 0.38, 0.21].concat(samples.map((x) => x[2])).forEach((lat, i, all) => {
        const s = samples[i % samples.length];
        onEngine({ type: "dictated", entry: { text: s[0], raw: s[0], grammar: i % 3 === 0, seconds: 3,
          latency: lat, app: s[1], time: now - 60 * (all.length - i) } });
      });
    },
  });
}

// Test helper: show only the talk box for a few seconds (to check it never takes focus).
async function talkDemo() {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  showTalk({ type: "begin", hint: "Listening" });
  for (let i = 0; i < 120; i++) { talk({ type: "level", value: 0.3 + 0.4 * Math.abs(Math.sin(i / 5)) }); await wait(32); }
  talk({ type: "transcribing" });
  await wait(800);
  talk({ type: "done", text: "Focus check finished." });
  await wait(2500);
  quit();
}

// --------------------------------------------------------------------- quit

async function quit() {
  if (quitting) return;
  quitting = true;
  await engine?.stop();
  tray?.destroy();
  if (updater?.ready) { updater.installOnQuit(); return; }    // a downloaded update installs now
  app.exit(0);
}

// Restart into the downloaded update: stop the engine first, so the installer can replace it.
async function installUpdate() {
  if (!updater?.ready || quitting) return;
  quitting = true;
  await engine?.stop();
  tray?.destroy();
  updater.install();
}

app.on("before-quit", (e) => {
  if (!quitting) {
    e.preventDefault();
    quit();
  }
});
app.on("window-all-closed", () => {});         // keep running in the tray
app.on("activate", () => showMain());           // Mac: clicking the Dock icon
