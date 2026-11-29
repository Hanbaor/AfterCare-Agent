import { defineConfig } from "vite";
import tailwind from "@tailwindcss/vite";

export default defineConfig({
  base: process.env.VITE_BASE_PATH || "/",
  plugins: [tailwind()],
});
