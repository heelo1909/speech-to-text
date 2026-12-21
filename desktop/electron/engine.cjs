// The Python speech engine, run as a child process. It talks newline-delimited JSON over
// stdin/stdout (see localdictation/server.py). If it stops unexpectedly it's restarted a
// few times, so a crash in the engine doesn't take the whole app down.

const { spawn } = require("child_process");
const { EventEmitter } = require("events");
const fs = require("fs");
const path = require("path");
const readline = require("readline");

const REPO = path.resolve(__dirname, "..", "..");

function engineCommand(app) {
  if (app.isPackaged) {
    const exe = process.platform === "win32" ? "LocalDictationEngine.exe" : "LocalDictationEngine";
    return { file: path.join(process.resourcesPath, "engine", exe), args: ["--server"], cwd: undefined };
  }
  // Running from source: the project's own Python environment.
  const python = process.platform === "win32"
    ? path.join(REPO, ".venv", "Scripts", "python.exe")
    : path.join(REPO, ".venv-mac", "bin", "python");
  return { file: python, args: [path.join(REPO, "dictate.py"), "--server"], cwd: REPO };
}

class Engine extends EventEmitter {
  constructor(app) {
    super();
    this.app = app;
    this.proc = null;
    this.restarts = 0;
    this.stopping = false;
  }

  start() {
    const { file, args, cwd } = engineCommand(this.app);
    if (!fs.existsSync(file)) {
      this.emit("message", { type: "state", state: "error",
        detail: `The speech engine is missing (${file}). Reinstall the app, or run setup.bat when working from source.` });
      return;
    }
    this.proc = spawn(file, args, {
      cwd, windowsHide: true, stdio: ["pipe", "pipe", "pipe"],
      env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUNBUFFERED: "1" },
    });
    readline.createInterface({ input: this.proc.stdout }).on("line", (line) => {
      if (!line.trim()) return;
      try {
        this.emit("message", JSON.parse(line));
      } catch {
        // not a message: ignore (the engine sends everything else to stderr)
      }
    });
    this.proc.stderr.on("data", () => {});          // drain, so the pipe never fills up
    this.proc.on("exit", (code) => {
      this.proc = null;
      if (this.stopping) return;
      if (this.restarts < 3) {
        this.restarts += 1;
        this.emit("message", { type: "state", state: "loading", detail: "Restarting the speech engine" });
        setTimeout(() => this.start(), 1000 * this.restarts);
      } else {
        this.emit("message", { type: "state", state: "error",
          detail: `The speech engine stopped (code ${code}). Open the log file for details.` });
      }
    });
  }

  send(message) {
    if (this.proc && this.proc.stdin.writable) {
      this.proc.stdin.write(JSON.stringify(message) + "\n");
    }
  }

  stop() {
    this.stopping = true;
    if (!this.proc) return Promise.resolve();
    const proc = this.proc;
    return new Promise((resolve) => {
      const timer = setTimeout(() => { proc.kill(); resolve(); }, 4000);
      proc.once("exit", () => { clearTimeout(timer); resolve(); });
      this.send({ cmd: "quit" });
      proc.stdin.end();
    });
  }
}

module.exports = { Engine };
