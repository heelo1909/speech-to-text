// The only bridge between the React windows and the rest of the app. Pages can listen to
// engine events and send a few named commands; they get no direct Node or file access.

const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("ld", {
  // Everything the main window needs on load: settings, state, history, etc.
  snapshot: () => ipcRenderer.invoke("snapshot"),
  onEngine: (callback) => {
    const listener = (_event, message) => callback(message);
    ipcRenderer.on("engine", listener);
    return () => ipcRenderer.removeListener("engine", listener);
  },
  apply: (cfg) => ipcRenderer.send("engine-cmd", { cmd: "apply", cfg }),
  tryCleanup: (text, app) => ipcRenderer.send("engine-cmd", { cmd: "try", text, app }),
  setupGrammar: () => ipcRenderer.send("engine-cmd", { cmd: "setupGrammar" }),
  noteUpdate: (id, text) => ipcRenderer.send("engine-cmd", { cmd: "noteUpdate", id, text }),
  noteDelete: (id) => ipcRenderer.send("engine-cmd", { cmd: "noteDelete", id }),
  noteTidy: (id) => ipcRenderer.send("engine-cmd", { cmd: "noteTidy", id }),
  setStartup: (on) => ipcRenderer.invoke("set-startup", on),
  checkForUpdates: () => ipcRenderer.send("update-check"),
  installUpdate: () => ipcRenderer.send("update-install"),
  openDownloads: () => ipcRenderer.send("update-open"),
  clearHistory: () => ipcRenderer.send("clear-history"),
  copy: (text) => ipcRenderer.send("copy", text),
  openLog: () => ipcRenderer.send("open-log"),

  // Talk box window only.
  onTalk: (callback) => {
    const listener = (_event, message) => callback(message);
    ipcRenderer.on("talk", listener);
    return () => ipcRenderer.removeListener("talk", listener);
  },
  talkHidden: () => ipcRenderer.send("talk-hidden"),
});
