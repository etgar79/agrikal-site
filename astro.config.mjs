import { defineConfig } from "astro/config";
// תצוגה ב-GitHub Pages: https://etgar79.github.io/agrikal-site/
// במעבר לדומיין: site=https://www.agrekal.co.il, base="/", PUBLIC_PREVIEW=false
export default defineConfig({
  site: process.env.SITE_URL || "https://etgar79.github.io",
  base: process.env.BASE_PATH ?? "/agrikal-site",
  trailingSlash: "ignore",
  build: { format: "directory" },
});
