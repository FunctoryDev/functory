// vite.config.js
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
import fs from "node:fs";

export default defineConfig({
  plugins: [
    react(),
    // 🧠 Plugin custom : génération du sitemap et robots.txt
    {
      name: "generate-sitemap",
      closeBundle: () => {
        const SITE = process.env.SITE_ORIGIN || "https://functory.dev";
        const distDir = path.resolve(__dirname, "dist");
        const articlesIndexPath = path.join(distDir, "articles-index.json");
        const now = new Date();

        // --- 1. Routes principales
        const staticRoutes = [
          { loc: `${SITE}/`, changefreq: "daily", priority: "1.0" },
          { loc: `${SITE}/catalog`, changefreq: "daily", priority: "0.9" },
          { loc: `${SITE}/articles`, changefreq: "daily", priority: "0.8" },
          { loc: `${SITE}/pricing`, changefreq: "weekly", priority: "0.6" },
          { loc: `${SITE}/changelog`, changefreq: "daily", priority: "0.6" },
          { loc: `${SITE}/about`, changefreq: "monthly", priority: "0.5" },
          { loc: `${SITE}/contact`, changefreq: "monthly", priority: "0.5" },
          { loc: `${SITE}/legal/terms`, changefreq: "yearly", priority: "0.3" },
          { loc: `${SITE}/legal/privacy`, changefreq: "yearly", priority: "0.3" },
        ];

        // --- 2. Articles (si le fichier existe)
        let articleUrls = [];
        if (fs.existsSync(articlesIndexPath)) {
          const items = JSON.parse(fs.readFileSync(articlesIndexPath, "utf-8"));
          articleUrls = items
            .filter(
              (a) =>
                a?.slug &&
                a?.published_at &&
                new Date(a.published_at) <= now
            )
            .map((a) => ({
              loc: `${SITE}/articles/${a.slug}`,
              lastmod: new Date(a.published_at).toISOString().slice(0, 10),
              changefreq: "weekly",
              priority: "0.7",
            }));
        }

        const urls = [...staticRoutes, ...articleUrls];

        // --- 3. Génération du XML
        const xml = [
          `<?xml version="1.0" encoding="UTF-8"?>`,
          `<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">`,
          ...urls.map((u) => {
            const lastmod = u.lastmod ? `<lastmod>${u.lastmod}</lastmod>` : "";
            return `<url><loc>${u.loc}</loc>${lastmod}<changefreq>${u.changefreq}</changefreq><priority>${u.priority}</priority></url>`;
          }),
          `</urlset>`,
        ].join("");

        fs.writeFileSync(path.join(distDir, "sitemap.xml"), xml, "utf-8");

        // --- 4. Génération du robots.txt
        const robots = `User-agent: *
Allow: /
Sitemap: ${SITE}/sitemap.xml
`;
        fs.writeFileSync(path.join(distDir, "robots.txt"), robots, "utf-8");

        console.log(`[vite] ✅ sitemap.xml & robots.txt generated (${urls.length} URLs)`);
      },
    },
  ],

  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
      "@editor": path.resolve(__dirname, "src/pages/editor"),
      "@pages": path.resolve(__dirname, "src/pages"),
      "@css": path.resolve(__dirname, "src/css"),
      "@static": path.resolve(__dirname, "src/static"),
      "@lib": path.resolve(__dirname, "src/lib"),
      "@assets": path.resolve(__dirname, "src/assets"),
      "@pyRunner": path.resolve(__dirname, "src/pyRunner.js"),
      "@pages/DetailFunction": path.resolve(__dirname, "src/pages/DetailFunction"),
    },
  },

  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      "/health": { target: "http://localhost:8000", changeOrigin: true },
      "/static": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
