#!/usr/bin/env python3
# alias_scanner.py — Scan/réécrit les imports relatifs en aliasés
# Scope: modifie uniquement ce qui est désigné par --only-under (répétable)
#        + les fichiers ajoutés via --also-file (répétable).
#
# Dry-run (par défaut): ne modifie rien, génère un rapport JSON.
# Write (--write)     : applique les réécritures + backups .bak.
# Snippets alias      : --generate-config
#
# EXEMPLES :
#   python3 alias_scanner.py --src src \
#     --only-under src/pages/editor \
#     --also-file src/pages/EditorPage.jsx
#
#   (appliquer)
#   python3 alias_scanner.py --src src \
#     --only-under src/pages/editor \
#     --also-file src/pages/EditorPage.jsx \
#     --write
#
#   (snippets de config)
#   python3 alias_scanner.py --src src --generate-config

import argparse, json, re, sys
from pathlib import Path
from collections import defaultdict

IMPORT_RE = re.compile(
    r"""(?x)
    (?:^|\s)import\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]   # import ... from 'x' | import 'x'
    |(?:^|\s)export\s+[^'"]*?\s+from\s+['"]([^'"]+)['"]       # export ... from 'x'
    |require\(\s*['"]([^'"]+)['"]\s*\)                        # require('x')
    |import\(\s*['"]([^'"]+)['"]\s*\)                         # import('x')
    """,
    re.MULTILINE,
)

CODE_EXTS = {".js", ".jsx", ".ts", ".tsx"}
RETAIN_EXTS = {".css", ".json"}
DEFAULT_IGNORE_DIRS = {"node_modules", "dist", "build", ".next", ".vite", ".turbo", ".git"}

def is_relative(p: str) -> bool:
    return p.startswith("./") or p.startswith("../")

def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return p.read_text(encoding="utf-8", errors="ignore")

def write_text(p: Path, s: str):
    p.write_text(s, encoding="utf-8")

def resolve_target(from_file: Path, spec: str) -> Path | None:
    if not is_relative(spec):
        return None
    base = from_file.parent
    abs_path = (base / spec).resolve()
    candidates = [abs_path]
    if abs_path.suffix == "":
        for ext in [".ts", ".tsx", ".js", ".jsx"]:
            candidates.append(Path(str(abs_path) + ext))
        for idx in ["index.ts", "index.tsx", "index.js", "index.jsx"]:
            candidates.append(abs_path / idx)
    for c in candidates:
        if c.exists():
            return c
    return None

def add_preferred_aliases(src_root: Path) -> dict[str, str]:
    aliases = {"@": str(src_root)}
    pages = src_root / "pages"
    editor_pages = pages / "editor"
    editor_top = src_root / "editor"
    projects = src_root / "projects"
    if editor_pages.exists() and editor_pages.is_dir():
        aliases["@editor"] = str(editor_pages)
    elif editor_top.exists() and editor_top.is_dir():
        aliases["@editor"] = str(editor_top)
    if projects.exists() and projects.is_dir():
        aliases["@projects"] = str(projects)
    if pages.exists() and pages.is_dir():
        aliases["@pages"] = str(pages)
    return aliases

def suggest_aliases(src_root: Path, targets: list[Path]) -> dict[str, str]:
    aliases = add_preferred_aliases(src_root)
    # Dossiers top-level
    for child in src_root.iterdir():
        if child.is_dir() and not child.name.startswith((".", "_")):
            aliases.setdefault(f"@{child.name}", str(child))
    # Fichiers directement sous src/ -> @<stem>
    for t in targets:
        try:
            rel = t.relative_to(src_root)
        except ValueError:
            continue
        if len(rel.parts) == 1 and t.is_file():
            stem = t.stem
            if stem and re.match(r"^[A-Za-z0-9_-]+$", stem):
                aliases.setdefault(f"@{stem}", str(t))
    return aliases

def to_alias_path(abs_target: Path, src_root: Path, aliases: dict[str, str], original_spec: str) -> str | None:
    # Trie par profondeur (chemin le plus spécifique d'abord)
    alias_items = sorted(aliases.items(), key=lambda kv: -len(Path(kv[1]).parts))
    for a, real in alias_items:
        real_p = Path(real).resolve()
        try:
            sub = abs_target.resolve().relative_to(real_p)
        except ValueError:
            continue
        out = (a if str(sub) == "." else str(Path(a) / sub)).replace("\\", "/")

        orig_has_ext = Path(original_spec).suffix != ""
        target_ext = abs_target.suffix.lower()

        # Ne retirer l'extension que si la sortie la contient vraiment
        if not orig_has_ext and target_ext in CODE_EXTS and out.endswith(target_ext):
            out = out[: -len(target_ext)]

        # Conserver .css/.json si l'original les avait
        if orig_has_ext and Path(original_spec).suffix.lower() in RETAIN_EXTS:
            if not out.endswith(Path(original_spec).suffix):
                out = out + Path(original_spec).suffix

        return out
    return None

def rewrite_imports_in_file(f: Path, src_root: Path, aliases: dict[str, str], apply_changes: bool):
    text = read_text(f)
    new_text = text
    changes = []

    matches = []
    for m in IMPORT_RE.finditer(text):
        val = next((g for g in m.groups() if g), None)
        if not val:
            continue
        matches.append((m.span(), val))

    replacements = []
    for (start, end), spec in matches:
        if not is_relative(spec):
            continue
        target = resolve_target(f, spec)
        if not target:
            continue
        alias_path = to_alias_path(target, src_root, aliases, spec)
        if not alias_path:
            continue
        replacements.append((spec, alias_path))

    replaced_count = 0
    for old, new in set(replacements):
        pattern = re.compile(rf"(['\"])({re.escape(old)})(\1)")
        new_text2, n = pattern.subn(rf"\1{new}\1", new_text)
        if n:
            changes.append((old, new, n))
            replaced_count += n
            new_text = new_text2

    if apply_changes and replaced_count:
        bak = f.with_suffix(f.suffix + ".bak")
        if not bak.exists():
            write_text(bak, text)
        write_text(f, new_text)

    return changes

def gather_files_under(under: Path) -> list[Path]:
    files = []
    for p in under.rglob("*"):
        if p.is_dir():
            if p.name in DEFAULT_IGNORE_DIRS:
                continue
            if any(part in DEFAULT_IGNORE_DIRS for part in p.parts):
                continue
            continue
        if p.suffix in CODE_EXTS and not any(part in DEFAULT_IGNORE_DIRS for part in p.parts):
            files.append(p)
    return files

def main():
    ap = argparse.ArgumentParser(description="Propose et applique des alias d'import (scope multi dossiers/fichiers).")
    ap.add_argument("--src", default="src", help="Racine source (par défaut: src)")
    ap.add_argument("--only-under", action="append", default=[],
                    help="Dossier à traiter (répétable). Ex: --only-under src/pages/editor")
    ap.add_argument("--also-file", action="append", default=[],
                    help="Fichier spécifique à inclure (répétable). Ex: --also-file src/pages/EditorPage.jsx")
    ap.add_argument("--write", action="store_true", help="Applique les changements (sinon dry-run)")
    ap.add_argument("--generate-config", action="store_true", help="Affiche les snippets vite/jsconfig")
    ap.add_argument("--report", default="aliases_report.json", help="Chemin du rapport JSON")
    args = ap.parse_args()

    root = Path.cwd()
    src_root = (root / args.src).resolve()
    if not src_root.exists():
        print(f"[!] Dossier source introuvable: {src_root}", file=sys.stderr)
        sys.exit(1)

    # Valeurs par défaut si rien n'est fourni
    default_dirs = ["src/pages/editor"]
    default_files = ["src/pages/EditorPage.jsx"]

    only_under = args.only_under if args.only_under else default_dirs
    also_file = args.also_file if args.also_file else default_files

    resolved_dirs = []
    for d in only_under:
        p = (root / d).resolve()
        if not p.exists() or not p.is_dir():
            print(f"[!] Dossier --only-under introuvable: {p}", file=sys.stderr)
            sys.exit(1)
        resolved_dirs.append(p)

    resolved_files = []
    for f in also_file:
        p = (root / f).resolve()
        if not p.exists() or not p.is_file():
            print(f"[!] Fichier --also-file introuvable: {p}", file=sys.stderr)
            sys.exit(1)
        if p.suffix in CODE_EXTS:
            resolved_files.append(p)
        else:
            print(f"[i] Ignoré (extension non JS/TS/JSX/TSX) : {p}")

    scoped_set = set()
    for d in resolved_dirs:
        for f in gather_files_under(d):
            scoped_set.add(f)
    for f in resolved_files:
        scoped_set.add(f)
    scoped_files = sorted(scoped_set)

    targets = []
    file_imports = defaultdict(list)
    for f in scoped_files:
        text = read_text(f)
        for m in IMPORT_RE.finditer(text):
            spec = next((g for g in m.groups() if g), None)
            if not spec or not is_relative(spec):
                continue
            t = resolve_target(f, spec)
            if t:
                targets.append(t)
                file_imports[f].append((spec, t))

    aliases = suggest_aliases(src_root, targets)

    per_file_changes = {}
    total_replacements = 0
    for f in scoped_files:
        changes = rewrite_imports_in_file(f, src_root, aliases, apply_changes=args.write)
        if changes:
            per_file_changes[str(f.relative_to(root))] = changes
            total_replacements += sum(n for _, _, n in changes)

    report = {
        "src_root": str(src_root),
        "scope_dirs": [str(d) for d in resolved_dirs],
        "scope_files": [str(f) for f in resolved_files],
        "aliases_suggested": aliases,
        "files_scanned_in_scope": len(scoped_files),
        "files_changed": len(per_file_changes),
        "total_replacements": total_replacements,
        "changes": per_file_changes,
    }
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"[scope dirs] {', '.join(str(d) for d in resolved_dirs) or '(none)'}")
    print(f"[scope files] {', '.join(str(f) for f in resolved_files) or '(none)'}")
    print(f"Fichiers scannés (dans le scope) : {len(scoped_files)}")
    print(f"Alias proposés : {json.dumps(aliases, indent=2)}")
    print(f"Fichiers modifiés : {len(per_file_changes)} | Remplacements : {total_replacements}")
    print(f"Rapport : {args.report}")

    if args.generate_config:
        # Snippet jsconfig/tsconfig
        paths = {}
        for a, real in aliases.items():
            if a == "@":
                paths["@/*"] = ["*"]
            else:
                try:
                    rel = str(Path(real).resolve().relative_to(src_root)).replace("\\", "/")
                except ValueError:
                    continue
                if rel == ".":
                    continue
                paths[f"{a}/*"] = [f"{rel}/*"]
        jsconfig = {
            "compilerOptions": {
                "baseUrl": args.src,
                "paths": paths,
                "checkJs": True
            },
            "include": [args.src]
        }

        # Snippet vite
        vite_alias_lines = []
        for a, real in aliases.items():
            rel_to_root = Path(real).resolve().relative_to(Path.cwd())
            vite_alias_lines.append(f"'{a}': path.resolve(__dirname, '{rel_to_root}')")
        vite_alias = ",\n      ".join(vite_alias_lines)

        print("\n--- jsconfig.json (snippet) ---")
        print(json.dumps(jsconfig, indent=2))
        print("\n--- vite.config.ts (snippet) ---")
        print("import path from 'node:path'\n// ...")
        print("export default {")
        print("  resolve: {")
        print("    alias: {")
        print(f"      {vite_alias}")
        print("    }")
        print("  }")
        print("}")

if __name__ == "__main__":
    main()
