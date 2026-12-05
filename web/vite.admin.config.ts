import preact from "@preact/preset-vite";
import { defineConfig } from "vite";

export default defineConfig({
  root: "admin",
  plugins: [preact()],
  publicDir: false,
  build: { outDir: "../../runs/scout-admin/static", emptyOutDir: true },
});
