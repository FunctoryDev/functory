// ssr_inspector_server.js
// - GET /          → page HTML avec input + preview
// - GET /ssr-proxy → renvoie le HTML brut en texte (pour le preview inline)
// - GET /snapshot  → ouvre la page distante rendue par le navigateur,
//                    mais avec tous les scripts et images retirés, et CSP
//                    pour bloquer JS & images.

import http from "node:http";

const PORT = process.env.PORT || 3001;

// Page HTML servie sur "/"
const HTML_PAGE = String.raw`<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <title>SSR HTML Inspector</title>
  <style>
    body {
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      max-width: 900px;
      margin: 40px auto;
      padding: 20px;
      line-height: 1.5;
      background: #0b1020;
      color: #f5f5f5;
    }
    h1 {
      margin-bottom: 0.2rem;
    }
    p.description {
      margin-top: 0.2rem;
      margin-bottom: 1.5rem;
      color: #b0b3c1;
    }
    .tag {
      display: inline-block;
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      background: #111827;
      border-radius: 999px;
      padding: 3px 8px;
      color: #9ca3af;
      border: 1px solid #1f2937;
      margin-bottom: 12px;
    }
    .input-row {
      display: flex;
      gap: 10px;
      margin-bottom: 10px;
      flex-wrap: wrap;
    }
    input[type="text"] {
      flex: 1 1 260px;
      padding: 10px;
      font-size: 14px;
      border-radius: 6px;
      border: 1px solid #333;
      background: #11182b;
      color: #f5f5f5;
      min-width: 0;
    }
    input[type="text"]::placeholder {
      color: #666f8e;
    }
    .buttons {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    button {
      padding: 10px 16px;
      font-size: 14px;
      border-radius: 6px;
      border: none;
      cursor: pointer;
      background: #3b82f6;
      color: white;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    button.secondary {
      background: #374151;
    }
    button:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }
    .status {
      font-family: monospace;
      font-size: 13px;
      margin-top: 4px;
      color: #9ca3af;
    }
    pre {
      margin-top: 20px;
      padding: 16px;
      background: #020617;
      color: #e5e7eb;
      white-space: pre-wrap;
      border-radius: 8px;
      overflow-x: auto;
      max-height: 70vh;
      font-size: 12px;
      border: 1px solid #1f2937;
    }
    a {
      color: #60a5fa;
    }
  </style>
</head>
<body>
  <div class="tag">SSR Inspector · HTML Only · No Remote JS</div>
  <h1>Inspecteur SSR</h1>
  <p class="description">
    Entre une URL. Tu peux soit voir le <strong>HTML brut</strong> ci-dessous,
    soit <strong>ouvrir un snapshot dans un nouvel onglet</strong> :
    HTML interprété, <strong>sans JavaScript</strong> et <strong>sans images</strong>.
  </p>

  <div class="input-row">
    <input
      id="urlInput"
      type="text"
      placeholder="http://localhost:3000/catalog"
      value="http://localhost:3000/catalog"
    />
    <div class="buttons">
      <button id="fetchBtn" onclick="fetchHTML()">
        🔍 Inspecter ici
      </button>
      <button class="secondary" onclick="openSnapshot()">
        🧾 Ouvrir snapshot (nouvel onglet)
      </button>
    </div>
  </div>
  <div id="status" class="status"></div>

  <pre id="output"></pre>

  <script>
    async function fetchHTML() {
      const input = document.getElementById("urlInput");
      const output = document.getElementById("output");
      const status = document.getElementById("status");
      const btn = document.getElementById("fetchBtn");

      const url = input.value.trim();
      if (!url) {
        status.textContent = "❌ Entre une URL valide.";
        return;
      }

      output.textContent = "";
      status.textContent = "⏳ Chargement...";
      btn.disabled = true;

      try {
        const res = await fetch("/ssr-proxy?url=" + encodeURIComponent(url));

        if (!res.ok) {
          const text = await res.text().catch(() => "");
          status.textContent = "❌ HTTP " + res.status + " " + res.statusText;
          output.textContent = text || "Aucun corps de réponse.";
          btn.disabled = false;
          return;
        }

        const text = await res.text();
        status.textContent = "✅ HTML brut reçu (" + text.length + " caractères).";
        // Ici on veut simplement regarder le HTML, pas l'interpréter.
        output.textContent = text;

      } catch (err) {
        status.textContent = "❌ Erreur réseau : " + err.message;
      } finally {
        btn.disabled = false;
      }
    }

    function openSnapshot() {
      const input = document.getElementById("urlInput");
      const status = document.getElementById("status");
      const url = input.value.trim();

      if (!url) {
        status.textContent = "❌ Entre une URL valide.";
        return;
      }

      // Ouvre une nouvelle page qui va chercher le HTML côté serveur
      window.open("/snapshot?url=" + encodeURIComponent(url), "_blank");
    }

    // ENTER dans l'input = inspecter ici
    document.getElementById("urlInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        fetchHTML();
      }
    });
  </script>
</body>
</html>`;

// Fonction de "nettoyage" basique : on supprime <script>...</script> et <img ...>
function stripScriptsAndImages(html, baseUrl) {
  // Supprimer tous les blocs <script>...</script>
  let sanitized = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "");

  // Supprimer toutes les images classiques
  sanitized = sanitized.replace(/<img\b[^>]*>/gi, "");

  // Supprimer tous les SVG inline <svg>...</svg>
  sanitized = sanitized.replace(/<svg\b[^>]*>[\s\S]*?<\/svg>/gi, "");

  // Réécrire les liens <a href="..."> pour repasser par /snapshot
  try {
    const base = new URL(baseUrl);

    sanitized = sanitized.replace(
      /<a\b[^>]*href="([^"]+)"[^>]*>/gi,
      (match, href) => {
        try {
          const resolved = new URL(href, base);

          // On ne réécrit que les liens qui restent sur le même origin
          if (resolved.origin !== base.origin) {
            return match;
          }

          const snapshotUrl =
            "/snapshot?url=" + encodeURIComponent(resolved.toString());

          // Remplace juste la valeur du href
          return match.replace(/href="[^"]*"/i, `href="${snapshotUrl}"`);
        } catch {
          return match;
        }
      }
    );
  } catch {
    // Si baseUrl est invalide, on laisse tel quel
  }

  return sanitized;
}

// Server HTTP simple sans dépendances externes
const server = http.createServer(async (req, res) => {
  try {
    const urlObj = new URL(req.url, `http://${req.headers.host}`);

    // 1) Page HTML principale
    if (urlObj.pathname === "/") {
      res.writeHead(200, {
        "Content-Type": "text/html; charset=utf-8",
      });
      res.end(HTML_PAGE);
      return;
    }

    // 2) Proxy SSR : /ssr-proxy?url=...
    if (urlObj.pathname === "/ssr-proxy") {
      const target = urlObj.searchParams.get("url");

      // CORS pour autoriser depuis n'importe quelle origine (utile si tu changes le host)
      res.setHeader("Access-Control-Allow-Origin", "*");

      if (!target) {
        res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Missing ?url= param");
        return;
      }

      try {
        const upstream = await fetch(target, {
          headers: {
            "User-Agent": "SSR-Inspector/1.0 (no-js)",
            "Accept": "text/html",
          },
        });

        const text = await upstream.text();

        res.writeHead(upstream.status, {
          "Content-Type": "text/plain; charset=utf-8",
        });
        res.end(text);
      } catch (err) {
        res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Proxy error: " + err.message);
      }
      return;
    }

    // 3) Snapshot dans un nouvel onglet : /snapshot?url=...
    if (urlObj.pathname === "/snapshot") {
      const target = urlObj.searchParams.get("url");

      if (!target) {
        res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Missing ?url= param");
        return;
      }

      try {
        const upstream = await fetch(target, {
          headers: {
            "User-Agent": "SSR-Inspector/1.0 (no-js)",
            "Accept": "text/html",
          },
        });

        const originalHtml = await upstream.text();
        const sanitized = stripScriptsAndImages(originalHtml, target);

        // On renvoie du HTML interprétable par le navigateur,
        // mais avec une CSP qui bloque JS & images.
        res.writeHead(upstream.status, {
          "Content-Type": "text/html; charset=utf-8",
          "Content-Security-Policy":
            "default-src 'none'; style-src 'unsafe-inline'; img-src 'none'; media-src 'none'; object-src 'none'; font-src 'none';",
        });

        // On garde la structure de la page distante autant que possible
        res.end(`<!-- Snapshot SSR (scripts & images supprimés) -->\n${sanitized}`);
      } catch (err) {
        res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Snapshot error: " + err.message);
      }
      return;
    }

    // 4) 404 pour le reste
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not found");
  } catch (err) {
    res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Internal server error: " + err.message);
  }
});

server.listen(PORT, () => {
  console.log(`✅ SSR Inspector server running at http://localhost:${PORT}`);
  console.log(`   → http://localhost:${PORT}`);
});
