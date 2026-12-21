import { resolve } from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Two pages: the main window and the talk box. Fonts and icons come straight from the
// repo's shared assets folder, so the Qt-era files and this app use the same ones.
export default defineConfig({
  base: "./",
  plugins: [react()],
  publicDir: resolve(__dirname, "../assets"),
  build: {
    outDir: "dist-ui",
    emptyOutDir: true,
    rollupOptions: {
      input: {
        main: resolve(__dirname, "index.html"),
        talkbox: resolve(__dirname, "talkbox.html"),
      },
    },
  },
});
