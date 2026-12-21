// Test helper (never used by people): with LD_CAPTURE=<folder>, the app saves screenshots
// of each tab once the engine is ready, then plays the talk box through its states with
// made-up levels and words and saves each one, then quits. Nothing here uses the microphone.

const fs = require("fs");
const path = require("path");

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

async function capture({ dir, mainWin, talkWin, sendTalk, showTalk, injectHistory, quit }) {
  fs.mkdirSync(dir, { recursive: true });
  const save = async (win, name) => {
    const img = await win.webContents.capturePage();
    fs.writeFileSync(path.join(dir, `${name}.png`), img.toPNG());
  };
  await wait(1500);
  await save(mainWin, "1-dictation-empty");

  injectHistory();
  await wait(600);
  await save(mainWin, "2-dictation-history");

  for (const [i, name] of [[1, "3b-notes"], [2, "3-cleanup"], [3, "4-settings"]]) {
    await mainWin.webContents.executeJavaScript(`document.querySelectorAll('.tab')[${i}].click()`);
    await wait(700);
    await save(mainWin, name);
  }
  await mainWin.webContents.executeJavaScript(`document.querySelectorAll('.tab')[0].click()`);

  showTalk({ type: "begin", hint: "Listening" });
  for (let i = 0; i < 90; i++) {
    sendTalk({ type: "level", value: 0.25 + 0.5 * Math.abs(Math.sin(i / 4)) * (i % 11 > 2 ? 1 : 0.3) });
    await wait(32);
  }
  await save(talkWin, "5-talk-listening-start");
  sendTalk({ type: "partial", text: "so the plan for tonight is ranked until ten and then" });
  await wait(200);
  await save(talkWin, "6-talk-listening");
  sendTalk({ type: "transcribing" });
  await wait(500);
  await save(talkWin, "7-talk-finishing");
  sendTalk({ type: "done", text: "So the plan for tonight is ranked until ten, and then we stop." });
  await wait(300);
  await save(talkWin, "8-talk-done");
  await wait(1600);
  showTalk({ type: "error", text: "Couldn't open the microphone. Check it's plugged in, or pick another one in Settings." });
  await wait(300);
  await save(talkWin, "9-talk-error");
  quit();
}

module.exports = { capture };
