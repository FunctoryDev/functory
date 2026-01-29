// Utilitaires d'édition & fichiers

export const nowIso = () => new Date().toISOString();

export const ext = (p = "") =>
  p.includes(".") ? p.split(".").pop().toLowerCase() : "";

export const langFor = (path) => {
  const e = ext(path);
  if (["py"].includes(e)) return "python";
  if (["js", "mjs", "cjs", "jsx"].includes(e)) return "javascript";
  if (["ts", "tsx"].includes(e)) return "typescript";
  if (["json"].includes(e)) return "json";
  if (["sh", "bash"].includes(e)) return "bash";
  return "text";
};

export const extForLang = (l) =>
  l === "python" ? ".py"
  : l === "javascript" ? ".js"
  : l === "typescript" ? ".ts"
  : l === "json" ? ".json"
  : l === "bash" ? ".sh"
  : ".txt";

export const sanitizeName = (name) => {
  let n = String(name || "").trim().replace(/\s+/g, "_");
  if (!/^[a-zA-Z0-9._/\-]+$/.test(n)) return null;
  n = n.replace(/^\/+/, "").replace(/\/{2,}/g, "/");
  if (!n) return null;
  if (n.length > 120) n = n.slice(0, 120);
  return n;
};

export const boilerplate = (lang) => {
  if (lang === "python") {
    return `# New Python file

def main(name: str = "world"):
  print("Hello", name)
  return {"greeted": name}
`;
  }
  if (lang === "javascript") {
    return `// New JavaScript file
export function main(args = {}) {
  console.log("Hello", args.name ?? "world");
  return { greeted: args.name ?? "world" };
}
`;
  }
  if (lang === "typescript") {
    return `// New TypeScript file
export function main(args: { name?: string } = {}) {
  const n = args.name ?? "world";
  console.log("Hello", n);
  return { greeted: n };
}
`;
  }
  if (lang === "json") return `{\n  "hello": "world"\n}\n`;
  if (lang === "bash") return `#!/usr/bin/env bash\n\necho "Hello world"\n`;
  return "";
};
