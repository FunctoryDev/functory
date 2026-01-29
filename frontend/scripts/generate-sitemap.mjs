// scripts/generate-sitemap.mjs
import fs from "node:fs";
import path from "node:path";

const SITE = process.env.SITE_ORIGIN || "https://functory.dev";
const distDir = path.resolve("dist");

// 1) Pages fixes (routées dans App.jsx)
const STATIC_ROUTES = [
  { loc: `${SITE}/`,               changefreq: "daily",  priority: "1.0" },
  { loc: `${SITE}/catalog`,        changefreq: "daily",  priority: "0.9" },
  { loc: `${SITE}/articles`,       changefreq: "daily",  priority: "0.8" },
  { loc: `${SITE}/pricing`,        changefreq: "weekly", priority: "0.6" },
  { loc: `${SITE}/changelog`,      changefreq: "daily",  priority: "0.6" },
  { loc: `${SITE}/about`,          changefreq: "monthly",priority: "0.5" },
  { loc: `${SITE}/contact`,        changefreq: "monthly",priority: "0.5" },
  { loc: `${SITE}/legal/terms`,    changefreq: "yearly", priority: "0.3" },
  { loc: `${SITE}/legal/privacy`,  changefreq: "yearly", priority: "0.3" },
];

// 2) Articles (index JSON copié dans le dist par ton build — cf. note plus bas)
const articlesIndexPath = path.join(distDir, "articles-index.json");
let articleUrls = [];
if (fs.existsSync(articlesIndexPath)) {
  const now = new Date();
  const items = JSON.parse(fs.readFileSync(articlesIndexPath, "utf-8"));
  for (const a of items || []) {
    const slug = a?.slug;
    const pub = a?.published_at;
    if (!slug || !pub) continue;
    const pubDt = new Date(pub);
    if (isNaN(pubDt)) continue;
    // 👉 visibilité progressive : seulement <= now()
    if (pubDt <= now) {
      articleUrls.push({
        loc: `${SITE}/articles/${slug}`,
        lastmod: pubDt.toISOString().slice(0, 10),
        changefreq: "weekly",
        priority: "0.7",
      });
    }
  }
}

const urls = [...STATIC_ROUTES, ...articleUrls];

const xml = [
  `<?xml version="1.0" encoding="UTF-8"?>`,
  `<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">`,
  ...urls.map(u => {
    const lastmod = u.lastmod ? `<lastmod>${u.lastmod}</lastmod>` : "";
    return `<url><loc>${u.loc}</loc>${lastmod}<changefreq>${u.changefreq}</changefreq><priority>${u.priority}</priority></url>`;
  }),
  `</urlset>`
].join("");

fs.writeFileSync(path.join(distDir, "sitemap.xml"), xml, "utf-8");

// robots.txt minimal
const robots = `User-agent: *
Allow: /
Sitemap: ${SITE}/sitemap.xml
`;
fs.writeFileSync(path.join(distDir, "robots.txt"), robots, "utf-8");

console.log(`[sitemap] generated ${urls.length} URLs → ${path.join(distDir, "sitemap.xml")}`);
