import React, { useEffect, useMemo, useRef, useState } from "react";
import ConfirmModal from "./ConfirmModal";
import NameModal from "./NameModal";
// Icons Lucide pour le style moderne
import { 
  File, Folder, FolderOpen, ChevronRight, ChevronDown, 
  Plus, FolderPlus, Trash2, Edit2, FileText 
} from "lucide-react";

// --- LOGIQUE METIER (Strictement inchangée) -------------------------------

function buildTree(paths) {
  const HIDDEN_BASENAMES = new Set(["pyproject.toml"]);
  const isHidden = (p) => {
    const base = String(p || "").split("/").filter(Boolean).pop();
    return HIDDEN_BASENAMES.has(base);
  };
  const root = { name: "", kind: "dir", path: "", children: new Map() };

  for (const p of paths) {
    if (isHidden(p)) continue;
    const parts = String(p || "").split("/").filter(Boolean);
    if (!parts.length) continue;

    let node = root;
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      const isLast = i === parts.length - 1;

      if (isLast && part === ".keep") break;
      if (isLast && HIDDEN_BASENAMES.has(part)) break;

      if (!node.children.has(part)) {
        node.children.set(
          part,
          isLast
            ? { name: part, kind: "file", path: [...parts].slice(0, i + 1).join("/") }
            : { name: part, kind: "dir",  path: [...parts].slice(0, i + 1).join("/"), children: new Map() }
        );
      }
      node = node.children.get(part);
    }
  }
  return root;
}

function sortChildren(map) {
  const arr = [...map.values()];
  arr.sort((a, b) => (a.kind === b.kind ? a.name.localeCompare(b.name) : a.kind === "dir" ? -1 : 1));
  return arr;
}

function dirAncestors(path = "") {
  const parts = String(path).split("/").filter(Boolean);
  const acc = [];
  for (let i = 0; i < parts.length - 1; i++) {
    acc.push(parts.slice(0, i + 1).join("/"));
  }
  return acc;
}

// --- COMPOSANT FILE TREE --------------------------------------------------

export default function FileTree({
  files = [],
  active,
  onOpen,
  onMove,
  onRename,
  onDelete,
  onCreateFile,
  onCreateFolder,
}) {
  const tree = useMemo(() => buildTree(files), [files]);

  // ---- DnD helpers
  const startDrag = (e, path, kind) => {
    e.stopPropagation();
    e.dataTransfer.setData("text/x-path", path);
    e.dataTransfer.setData("text/x-kind", kind);
    e.dataTransfer.effectAllowed = "move";
  };
  const allowDropHere = (e) => {
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = "move";
  };
  const dropInto = (e, dirPath) => {
    e.preventDefault();
    e.stopPropagation();
    const from = e.dataTransfer.getData("text/x-path");
    const fromKind = e.dataTransfer.getData("text/x-kind") || "file";
    if (!from) return;
    if (fromKind === "dir" && (dirPath === from || (dirPath && dirPath.startsWith(from + "/")))) return;
    const base = from.split("/").pop();
    const to = (dirPath ? dirPath + "/" : "") + base;
    if (from !== to) onMove?.({ from, to, kind: fromKind });
  };

  // ---- Context menu
  const [menu, setMenu] = useState(null);
  const menuRef = useRef(null);
  useEffect(() => {
    const onDocMouseDown = (e) => {
      if (menuRef.current && menuRef.current.contains(e.target)) return;
      setMenu(null);
    };
    const onScrollAny = () => setMenu(null);
    window.addEventListener("mousedown", onDocMouseDown);
    window.addEventListener("scroll", onScrollAny, true);
    return () => {
      window.removeEventListener("mousedown", onDocMouseDown);
      window.removeEventListener("scroll", onScrollAny, true);
    };
  }, []);
  const openContextMenu = (e, node) => {
    e.preventDefault();
    e.stopPropagation();
    if (node.kind === "dir" && !node.name) return;
    setMenu({ x: e.clientX, y: e.clientY, path: node.path, kind: node.kind, name: node.name });
  };

  // ---- Inline rename
  const [editing, setEditing] = useState(null);
  const startRename = (node) => { setMenu(null); setEditing({ path: node.path, kind: node.kind, value: node.name }); };
  const commitRename = () => {
    if (!editing) return;
    const base = editing.value.trim();
    const currentBase = (editing.path || "").split("/").pop();
    setEditing(null);
    if (!base || base === currentBase) return;
    onRename?.({ path: editing.path, kind: editing.kind, newBase: base });
  };

  // ---- Delete modal
  const [confirm, setConfirm] = useState(null);
  const askDelete = (node) => {
    setMenu(null);
    if (node.kind === "dir") {
      const count = files.filter((p) => p.startsWith(node.path + "/")).length;
      setConfirm({
        path: node.path,
        kind: "dir",
        message: `Delete the folder “${node.name}”` + (count ? ` and ${count} file(s) inside?` : " ?"),
      });
    } else {
      setConfirm({ path: node.path, kind: "file", message: `Delete “${node.name}” ?` });
    }
  };
  const confirmDelete = () => { if (!confirm) return; onDelete?.({ path: confirm.path, kind: confirm.kind }); setConfirm(null); };

  // ---- Create modals
  const [showNewFile, setShowNewFile] = useState(false);
  const [showNewFolder, setShowNewFolder] = useState(false);
  const [createBaseDir, setCreateBaseDir] = useState("");

  // ---- Etat d'ouverture
  const [openDirs, setOpenDirs] = useState(() => new Set());
  useEffect(() => {
    if (!active) return;
    const ancestors = dirAncestors(active);
    if (ancestors.length === 0) return;
    setOpenDirs((prev) => {
      const next = new Set(prev);
      for (const a of ancestors) next.add(a);
      return next;
    });
  }, [active]);

  const toggleDir = (dirPath) => {
    setOpenDirs((prev) => {
      const next = new Set(prev);
      if (next.has(dirPath)) next.delete(dirPath);
      else next.add(dirPath);
      return next;
    });
  };

  // ---- Render Row Recursive

  const padPerLevel = 16; 

  const Row = ({ depth, node }) => {
    const padLeft = depth * padPerLevel + 12;
    
    // --- FILE
    if (node.kind === "file") {
      const isEditing = editing && editing.path === node.path;
      const isActive = active === node.path;
      
      return (
        <div
          key={node.path}
          className={`
            group relative flex items-center py-1.5 pr-2 my-0.5 text-sm rounded-lg transition-all duration-200 cursor-pointer select-none
            ${isActive 
              ? "bg-slate-100 text-black font-semibold shadow-sm ring-1 ring-slate-200" 
              : "text-slate-600 hover:bg-slate-50 hover:text-black hover:translate-x-1"
            }
          `}
          style={{ paddingLeft: padLeft }}
          draggable
          onDragStart={(e) => startDrag(e, node.path, "file")}
          onDragOver={allowDropHere}
          onDrop={(e) => dropInto(e, node.path.split("/").slice(0, -1).join("/"))}
          onContextMenu={(e) => openContextMenu(e, node)}
          onClick={(e) => { e.stopPropagation(); onOpen?.(node.path); }}
          title={node.path}
        >
          {depth > 0 && (
             <div className="absolute left-[19px] top-0 bottom-0 w-px bg-slate-100 opacity-0 group-hover:opacity-100 transition-opacity" />
          )}

          {isEditing ? (
            <div className="flex items-center gap-2 flex-1 min-w-0">
              <File size={15} className="text-slate-400 shrink-0" />
              <input
                autoFocus
                value={editing.value}
                onChange={(e) => setEditing({ ...editing, value: e.target.value })}
                onKeyDown={(e) => { if (e.key === "Enter") commitRename(); else if (e.key === "Escape") setEditing(null); }}
                onBlur={commitRename}
                className="flex-1 min-w-0 bg-white border border-blue-500 rounded px-1 py-0.5 text-xs focus:outline-none shadow-sm"
                placeholder="Rename"
                onClick={(e) => e.stopPropagation()}
              />
            </div>
          ) : (
            <div className="flex items-center gap-2.5 flex-1 min-w-0 overflow-hidden">
              <FileText size={15} className={isActive ? "text-sky-600" : "text-slate-400 group-hover:text-slate-500"} />
              <span className="truncate">{node.name}</span>
            </div>
          )}
        </div>
      );
    }

    // --- FOLDER
    const isEditing = editing && editing.path === node.path;
    const childrenArr = sortChildren(node.children);
    const isRoot = !node.name;
    const isOpen = isRoot ? true : openDirs.has(node.path);

    return (
      <div key={node.path || "root"}>
        {node.name ? (
          <div
            className={`
              group relative flex items-center py-1.5 pr-2 my-0.5 text-sm rounded-lg transition-all duration-200 cursor-pointer select-none
              ${isOpen ? "text-black" : "text-slate-600"}
              hover:bg-slate-50 hover:text-black
            `}
            style={{ paddingLeft: padLeft - 18 }}
            draggable
            onDragStart={(e) => startDrag(e, node.path, "dir")}
            onDragOver={allowDropHere}
            onDrop={(e) => dropInto(e, node.path)}
            onContextMenu={(e) => openContextMenu(e, node)}
            onClick={(e) => { e.stopPropagation(); if (!isEditing) toggleDir(node.path); }}
            title={node.path || "/"}
          >
            {isEditing ? (
              <div className="flex items-center gap-2 flex-1 min-w-0 pl-[18px]">
                {isOpen ? <FolderOpen size={16} /> : <Folder size={16} />}
                <input
                  autoFocus
                  value={editing.value}
                  onChange={(e) => setEditing({ ...editing, value: e.target.value })}
                  onKeyDown={(e) => { if (e.key === "Enter") commitRename(); else if (e.key === "Escape") setEditing(null); }}
                  onBlur={commitRename}
                  className="flex-1 min-w-0 bg-white border border-blue-500 rounded px-1 py-0.5 text-xs focus:outline-none shadow-sm"
                  placeholder="Rename"
                  onClick={(e) => e.stopPropagation()}
                />
              </div>
            ) : (
              <div className="flex items-center gap-0.5 flex-1 min-w-0 overflow-hidden">
                <div className="p-0.5 rounded-md text-slate-400 group-hover:text-black transition-colors">
                  {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                </div>
                <div className="flex items-center gap-2 truncate">
                  <Folder size={16} className={`text-sky-500/80 fill-sky-500/10 ${isOpen ? "text-sky-600" : ""}`} />
                  <span className="font-medium truncate">{node.name}</span>
                </div>
              </div>
            )}
          </div>
        ) : null}

        {isOpen && (
          <div
            onDragOver={allowDropHere}
            onDrop={(e) => dropInto(e, node.path)}
          >
            {childrenArr.map((child) => (
              <Row key={child.path} depth={node.name ? depth + 1 : depth} node={child} />
            ))}
          </div>
        )}
      </div>
    );
  };

  return (
    // CONTAINER PRINCIPAL
    // h-fit : prend uniquement la hauteur nécessaire
    // max-h-full : permet de scroller si ça dépasse la hauteur du parent
    <div
      className="bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col h-fit max-h-full overflow-hidden"
      onDragOver={allowDropHere}
      onDrop={(e) => dropInto(e, "")}
    >
      {/* HEADER */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100 bg-white z-10">
        <h3 className="text-xs font-bold text-slate-400 uppercase tracking-widest flex items-center gap-2">
           Files
        </h3>
        <div className="flex items-center gap-1">
          <button
            className="p-1.5 text-slate-400 hover:text-black hover:bg-slate-100 rounded-md transition-colors"
            title="New file"
            onClick={() => { setCreateBaseDir(""); setShowNewFile(true); }}
            type="button"
          >
            <Plus size={16} />
          </button>
          <button
            className="p-1.5 text-slate-400 hover:text-black hover:bg-slate-100 rounded-md transition-colors"
            title="New folder"
            onClick={() => { setCreateBaseDir(""); setShowNewFolder(true); }}
            type="button"
          >
            <FolderPlus size={16} />
          </button>
        </div>
      </div>

      {/* ARBRE (Scrollable uniquement si nécessaire) */}
      <div className="overflow-y-auto px-2 py-3 custom-scrollbar">
        <Row depth={0} node={tree} />
      </div>

      {/* MENU CONTEXTUEL */}
      {menu && (
        <div
          ref={menuRef}
          className="fixed z-50 bg-white/95 backdrop-blur-sm border border-slate-200/60 rounded-xl shadow-2xl ring-1 ring-black/5 overflow-hidden text-sm w-48 animate-in fade-in zoom-in-95 duration-100"
          style={{ left: menu.x + 2, top: menu.y + 2 }}
          onMouseDown={(e) => e.stopPropagation()}
        >
            <div className="px-3 py-2 text-xs font-semibold text-slate-400 border-b border-slate-100 truncate">
               {menu.name}
            </div>
          <div className="p-1">
            {menu.kind === "file" && (
              <button
                className="w-full text-left flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-slate-100 text-slate-700 hover:text-black transition-colors"
                onClick={() => { onOpen?.(menu.path); setMenu(null); }}
                type="button"
              >
                <FileText size={14} /> Open
              </button>
            )}
            {menu.kind === "dir" && (
              <>
                <button
                   className="w-full text-left flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-slate-100 text-slate-700 hover:text-black transition-colors"
                  onClick={() => { setCreateBaseDir(menu.path); setShowNewFile(true); setMenu(null); }}
                  type="button"
                >
                  <Plus size={14} /> New file...
                </button>
                <button
                   className="w-full text-left flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-slate-100 text-slate-700 hover:text-black transition-colors"
                  onClick={() => { setCreateBaseDir(menu.path); setShowNewFolder(true); setMenu(null); }}
                  type="button"
                >
                  <FolderPlus size={14} /> New folder...
                </button>
                <div className="h-px bg-slate-100 my-1 mx-2" />
              </>
            )}
            <button
               className="w-full text-left flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-slate-100 text-slate-700 hover:text-black transition-colors"
              onClick={() => { startRename({ path: menu.path, kind: menu.kind, name: menu.name }); setMenu(null); }}
              type="button"
            >
              <Edit2 size={14} /> Rename
            </button>
            <button
               className="w-full text-left flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-red-50 text-red-600 hover:text-red-700 transition-colors"
              onClick={() => { askDelete({ path: menu.path, kind: menu.kind, name: menu.name }); }}
              type="button"
            >
              <Trash2 size={14} /> Delete
            </button>
          </div>
        </div>
      )}

      {/* MODALES */}
      <NameModal
        open={showNewFile}
        title="New file"
        label="File path"
        placeholder={`${createBaseDir ? createBaseDir + "/" : ""}main.py`}
        initialValue={createBaseDir ? createBaseDir + "/" : ""}
        confirmText="Create file"
        onSubmit={(val) => { setShowNewFile(false); onCreateFile?.(val); }}
        onCancel={() => setShowNewFile(false)}
      />
      <NameModal
        open={showNewFolder}
        title="New folder"
        label="Folder path"
        placeholder={`${createBaseDir ? createBaseDir + "/" : ""}src/utils`}
        initialValue={createBaseDir ? createBaseDir + "/" : ""}
        confirmText="Create folder"
        onSubmit={(val) => { setShowNewFolder(false); onCreateFolder?.(val); }}
        onCancel={() => setShowNewFolder(false)}
      />

      <ConfirmModal
        open={!!confirm}
        title="Delete Item"
        message={confirm?.message}
        confirmText="Delete"
        cancelText="Cancel"
        onConfirm={confirmDelete}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}