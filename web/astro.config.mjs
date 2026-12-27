import { defineConfig } from "astro/config";
import vercel from "@astrojs/vercel";

// Every page is built ahead of time. Only src/pages/api/ runs on the server.
export default defineConfig({
  // Set SITE_URL in Vercel once there is a domain. Until then Vercel's own address is used.
  site:
    process.env.SITE_URL ??
    (process.env.VERCEL_PROJECT_PRODUCTION_URL
      ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
      : "http://localhost:4321"),
  adapter: vercel(),
});
