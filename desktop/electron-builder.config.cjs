// electron-builder settings. LD_VARIANT picks which engine build goes inside:
//   small  Windows installer (.exe); GPU support downloads on first run on NVIDIA PCs
//   full   Windows folder with GPU support included (zipped by the build script)
//   mac    Apple Silicon app (signed and put in a .dmg by the build script)
const variant = process.env.LD_VARIANT || "small";

module.exports = {
  appId: "com.localdictation.app",
  productName: "Local Dictation",
  executableName: "LocalDictation",
  copyright: "Copyright © 2026 Moses (heelo1909). MIT License.",
  directories: { output: `dist/${variant}` },
  // capture.cjs is the screenshot test helper; it only runs when LD_CAPTURE is set.
  files: ["electron/**", "dist-ui/**", "package.json"],
  extraResources: [
    { from: `../build/engine-${variant}/engine`, to: "engine" },
    { from: "../assets", to: "assets", filter: ["app.png", "app.ico", "tray/**"] },
  ],
  asar: true,
  // Where updates come from: the installed Windows app reads latest.yml from GitHub Releases.
  publish: [{ provider: "github", owner: "heelo1909", repo: "speech-to-text" }],
  win: {
    icon: "../assets/app.ico",
    target: variant === "full" ? ["dir"] : ["nsis"],
  },
  nsis: {
    oneClick: true,                // installs for this user, no admin rights needed
    perMachine: false,
    deleteAppDataOnUninstall: false,
    artifactName: "LocalDictation-${version}-windows-setup.${ext}",
    shortcutName: "Local Dictation",
  },
  mac: {
    icon: "../assets/app.png",
    target: ["dir"],
    category: "public.app-category.productivity",
    identity: null,                 // signed ad hoc by the build script instead
    extendInfo: {
      NSMicrophoneUsageDescription:
        "Local Dictation listens while you hold your hotkey, and turns your speech into text on this Mac. Nothing you say leaves your computer.",
    },
  },
};
