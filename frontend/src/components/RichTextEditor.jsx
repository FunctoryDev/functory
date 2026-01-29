// src/components/RichTextEditor.jsx
import React from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Underline from "@tiptap/extension-underline";
import Placeholder from "@tiptap/extension-placeholder";
import {
  Bold, Italic, Underline as UnderlineIcon,
  Heading2, Heading3, List, ListOrdered,
  Quote, Code, Undo2, Redo2, Minus, Maximize2
} from "lucide-react";

/**
 * Convertit le HTML TipTap en Markdown simplifié
 */
function htmlToMarkdown(html) {
  if (!html) return "";

  let md = html
    // Paragraphes
    .replace(/<p><\/p>/g, '\n')
    .replace(/<p>/g, '')
    .replace(/<\/p>/g, '\n\n')
    // Headers (H1 converti en H2 car H1 = titre de l'article)
    .replace(/<h1>(.*?)<\/h1>/g, '## $1\n\n')
    .replace(/<h2>(.*?)<\/h2>/g, '## $1\n\n')
    .replace(/<h3>(.*?)<\/h3>/g, '### $1\n\n')
    // Bold, Italic, Underline
    .replace(/<strong>(.*?)<\/strong>/g, '**$1**')
    .replace(/<em>(.*?)<\/em>/g, '*$1*')
    .replace(/<u>(.*?)<\/u>/g, '_$1_')
    .replace(/<code>(.*?)<\/code>/g, '`$1`')
    // Lists - handle nested structure
    .replace(/<ul>/g, '')
    .replace(/<\/ul>/g, '')
    .replace(/<ol>/g, '')
    .replace(/<\/ol>/g, '')
    .replace(/<li><p>(.*?)<\/p><\/li>/gs, '- $1\n')
    .replace(/<li>(.*?)<\/li>/gs, '- $1\n')
    // Blockquote
    .replace(/<blockquote><p>(.*?)<\/p><\/blockquote>/gs, '> $1\n\n')
    .replace(/<blockquote>(.*?)<\/blockquote>/gs, '> $1\n\n')
    // Code block
    .replace(/<pre><code>([\s\S]*?)<\/code><\/pre>/g, '```\n$1\n```\n\n')
    // Horizontal rule
    .replace(/<hr>/g, '\n---\n\n')
    // Line breaks
    .replace(/<br\s*\/?>/g, '\n')
    // Clean up
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  return md;
}

/**
 * Convertit le Markdown en HTML pour TipTap
 */
function markdownToHtml(md) {
  if (!md) return "<p></p>";

  // Traiter ligne par ligne pour les listes
  const lines = md.split('\n');
  let html = '';
  let inList = false;
  let listType = '';

  for (let i = 0; i < lines.length; i++) {
    let line = lines[i];

    // Escape HTML
    line = line
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');

    // Headers
    if (line.match(/^### /)) {
      if (inList) { html += `</${listType}>`; inList = false; }
      html += `<h3>${line.slice(4)}</h3>`;
      continue;
    }
    if (line.match(/^## /)) {
      if (inList) { html += `</${listType}>`; inList = false; }
      html += `<h2>${line.slice(3)}</h2>`;
      continue;
    }
    if (line.match(/^# /)) {
      if (inList) { html += `</${listType}>`; inList = false; }
      html += `<h2>${line.slice(2)}</h2>`; // H1 -> H2
      continue;
    }

    // Horizontal rule
    if (line.match(/^---$/)) {
      if (inList) { html += `</${listType}>`; inList = false; }
      html += '<hr>';
      continue;
    }

    // Blockquote
    if (line.match(/^&gt; /)) {
      if (inList) { html += `</${listType}>`; inList = false; }
      html += `<blockquote><p>${line.slice(5)}</p></blockquote>`;
      continue;
    }

    // Bullet list
    if (line.match(/^- /)) {
      if (!inList || listType !== 'ul') {
        if (inList) html += `</${listType}>`;
        html += '<ul>';
        inList = true;
        listType = 'ul';
      }
      html += `<li><p>${formatInline(line.slice(2))}</p></li>`;
      continue;
    }

    // Ordered list
    if (line.match(/^\d+\. /)) {
      if (!inList || listType !== 'ol') {
        if (inList) html += `</${listType}>`;
        html += '<ol>';
        inList = true;
        listType = 'ol';
      }
      const content = line.replace(/^\d+\. /, '');
      html += `<li><p>${formatInline(content)}</p></li>`;
      continue;
    }

    // Close list if we're in one and hit a non-list line
    if (inList && line.trim() !== '') {
      html += `</${listType}>`;
      inList = false;
    }

    // Empty line
    if (line.trim() === '') {
      if (inList) {
        html += `</${listType}>`;
        inList = false;
      }
      continue;
    }

    // Regular paragraph
    html += `<p>${formatInline(line)}</p>`;
  }

  // Close any remaining list
  if (inList) {
    html += `</${listType}>`;
  }

  return html || '<p></p>';
}

/**
 * Formate le texte inline (bold, italic, code, etc.)
 */
function formatInline(text) {
  return text
    // Code blocks (before other transformations)
    .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
    // Bold & Italic combined
    .replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
    // Bold
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    // Italic
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    // Underline
    .replace(/_(.+?)_/g, '<u>$1</u>')
    // Inline code
    .replace(/`([^`]+)`/g, '<code>$1</code>');
}

/**
 * Bouton de la toolbar
 */
function ToolbarButton({ onClick, isActive, disabled, title, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={title}
      className={`p-1.5 rounded-md transition-colors ${
        isActive
          ? "bg-slate-800 text-white"
          : "text-slate-500 hover:text-slate-800 hover:bg-slate-100"
      } ${disabled ? "opacity-40 cursor-not-allowed" : ""}`}
    >
      {children}
    </button>
  );
}

/**
 * Séparateur de toolbar
 */
function ToolbarSeparator() {
  return <div className="w-px h-5 bg-slate-200 mx-1" />;
}

/**
 * Éditeur de texte riche avec TipTap
 */
export default function RichTextEditor({
  value = "",
  onChange,
  onExpand,
  placeholder = "Write something...",
  disabled = false,
  className = "",
  minHeight = "120px",
  maxHeight = "300px",
  showExpandButton = true,
}) {
  const [isFocused, setIsFocused] = React.useState(false);

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: {
          levels: [2, 3], // Seulement H2 et H3, pas de H1
        },
        strike: false, // Désactiver le texte barré
      }),
      Underline,
      Placeholder.configure({
        placeholder,
        emptyEditorClass: "is-editor-empty",
      }),
    ],
    content: markdownToHtml(value),
    editable: !disabled,
    onUpdate: ({ editor }) => {
      const html = editor.getHTML();
      const markdown = htmlToMarkdown(html);
      onChange?.(markdown);
    },
    onFocus: () => setIsFocused(true),
    onBlur: () => setIsFocused(false),
  });

  // Sync content when value changes externally
  React.useEffect(() => {
    if (editor && !isFocused) {
      const currentMd = htmlToMarkdown(editor.getHTML());
      if (currentMd !== value) {
        editor.commands.setContent(markdownToHtml(value));
      }
    }
  }, [value, editor, isFocused]);

  // Update editable state
  React.useEffect(() => {
    if (editor) {
      editor.setEditable(!disabled);
    }
  }, [disabled, editor]);

  if (!editor) {
    return (
      <div className={`border border-slate-200 rounded-xl bg-slate-50 animate-pulse ${className}`} style={{ minHeight }} />
    );
  }

  return (
    <div
      className={`border rounded-xl overflow-hidden transition-colors ${
        isFocused ? "border-slate-400 ring-2 ring-slate-100" : "border-slate-200"
      } ${disabled ? "opacity-60 bg-slate-50" : "bg-white"} ${className}`}
    >
      {/* Toolbar */}
      <div className="flex items-center gap-0.5 px-2 py-1.5 border-b border-slate-100 bg-slate-50 flex-wrap">
        {/* Text formatting */}
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleBold().run()}
          isActive={editor.isActive("bold")}
          disabled={disabled}
          title="Bold (Ctrl+B)"
        >
          <Bold size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleItalic().run()}
          isActive={editor.isActive("italic")}
          disabled={disabled}
          title="Italic (Ctrl+I)"
        >
          <Italic size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleUnderline().run()}
          isActive={editor.isActive("underline")}
          disabled={disabled}
          title="Underline (Ctrl+U)"
        >
          <UnderlineIcon size={15} />
        </ToolbarButton>

        <ToolbarSeparator />

        {/* Headings - seulement H2 et H3 */}
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}
          isActive={editor.isActive("heading", { level: 2 })}
          disabled={disabled}
          title="Heading"
        >
          <Heading2 size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}
          isActive={editor.isActive("heading", { level: 3 })}
          disabled={disabled}
          title="Subheading"
        >
          <Heading3 size={15} />
        </ToolbarButton>

        <ToolbarSeparator />

        {/* Lists */}
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleBulletList().run()}
          isActive={editor.isActive("bulletList")}
          disabled={disabled}
          title="Bullet list"
        >
          <List size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
          isActive={editor.isActive("orderedList")}
          disabled={disabled}
          title="Numbered list"
        >
          <ListOrdered size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleBlockquote().run()}
          isActive={editor.isActive("blockquote")}
          disabled={disabled}
          title="Quote"
        >
          <Quote size={15} />
        </ToolbarButton>

        <ToolbarSeparator />

        {/* Code & HR */}
        <ToolbarButton
          onClick={() => editor.chain().focus().toggleCode().run()}
          isActive={editor.isActive("code")}
          disabled={disabled}
          title="Inline code"
        >
          <Code size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().setHorizontalRule().run()}
          disabled={disabled}
          title="Horizontal rule"
        >
          <Minus size={15} />
        </ToolbarButton>

        <ToolbarSeparator />

        {/* Undo/Redo */}
        <ToolbarButton
          onClick={() => editor.chain().focus().undo().run()}
          disabled={disabled || !editor.can().undo()}
          title="Undo (Ctrl+Z)"
        >
          <Undo2 size={15} />
        </ToolbarButton>
        <ToolbarButton
          onClick={() => editor.chain().focus().redo().run()}
          disabled={disabled || !editor.can().redo()}
          title="Redo (Ctrl+Shift+Z)"
        >
          <Redo2 size={15} />
        </ToolbarButton>

        {/* Expand button */}
        {showExpandButton && onExpand && (
          <>
            <div className="flex-1" />
            <ToolbarButton
              onClick={onExpand}
              disabled={disabled}
              title="Expand editor"
            >
              <Maximize2 size={15} />
            </ToolbarButton>
          </>
        )}
      </div>

      {/* Editor content */}
      <EditorContent
        editor={editor}
        className="prose prose-sm max-w-none overflow-y-auto px-4 py-3"
        style={{ minHeight, maxHeight }}
      />

      {/* Styles for the editor */}
      <style>{`
        .ProseMirror {
          outline: none;
          min-height: inherit;
        }
        .ProseMirror > * + * {
          margin-top: 0.5em;
        }
        .ProseMirror p {
          margin: 0.25em 0;
          line-height: 1.6;
        }
        .ProseMirror h2 {
          font-size: 1.25em;
          font-weight: 700;
          margin: 1em 0 0.5em;
          line-height: 1.3;
        }
        .ProseMirror h3 {
          font-size: 1.1em;
          font-weight: 600;
          margin: 0.75em 0 0.35em;
          line-height: 1.3;
        }
        .ProseMirror ul {
          list-style-type: disc;
          padding-left: 1.5em;
          margin: 0.5em 0;
        }
        .ProseMirror ol {
          list-style-type: decimal;
          padding-left: 1.5em;
          margin: 0.5em 0;
        }
        .ProseMirror li {
          margin: 0.15em 0;
          line-height: 1.5;
        }
        .ProseMirror li p {
          margin: 0;
        }
        .ProseMirror li::marker {
          color: #64748b;
        }
        .ProseMirror blockquote {
          border-left: 3px solid #cbd5e1;
          padding-left: 1em;
          margin: 0.75em 0;
          color: #64748b;
          font-style: italic;
        }
        .ProseMirror blockquote p {
          margin: 0;
        }
        .ProseMirror code {
          background: #f1f5f9;
          color: #0f172a;
          padding: 0.15em 0.4em;
          border-radius: 4px;
          font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
          font-size: 0.9em;
        }
        .ProseMirror pre {
          background: #1e293b;
          color: #e2e8f0;
          padding: 0.75em 1em;
          border-radius: 8px;
          font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
          font-size: 0.9em;
          overflow-x: auto;
          margin: 0.75em 0;
        }
        .ProseMirror pre code {
          background: none;
          padding: 0;
          color: inherit;
        }
        .ProseMirror hr {
          border: none;
          border-top: 2px solid #e2e8f0;
          margin: 1.5em 0;
        }
        .ProseMirror u {
          text-decoration: underline;
        }
        .ProseMirror.is-editor-empty:first-child::before {
          content: attr(data-placeholder);
          float: left;
          color: #94a3b8;
          pointer-events: none;
          height: 0;
        }
        .ProseMirror p.is-editor-empty:first-child::before {
          content: attr(data-placeholder);
          float: left;
          color: #94a3b8;
          pointer-events: none;
          height: 0;
        }
      `}</style>
    </div>
  );
}

/**
 * Version étendue (modal) de l'éditeur
 */
export function ExpandedRichTextEditor({
  open,
  onClose,
  value,
  onChange,
  disabled = false,
}) {
  const [localValue, setLocalValue] = React.useState(value);

  // Sync on open
  React.useEffect(() => {
    if (open) {
      setLocalValue(value);
    }
  }, [open, value]);

  // Handle change and propagate
  const handleChange = (newValue) => {
    setLocalValue(newValue);
    onChange?.(newValue);
  };

  // Escape to close
  React.useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape") onClose?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 sm:p-6">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/70 transition-opacity"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative w-full max-w-4xl h-[85vh] bg-white rounded-2xl shadow-2xl flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50">
          <h3 className="font-bold text-slate-900">Edit Description</h3>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-slate-200 text-slate-500 hover:text-slate-800 transition-colors"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Editor - prend tout l'espace restant */}
        <div className="flex-1 overflow-hidden">
          <RichTextEditor
            value={localValue}
            onChange={handleChange}
            disabled={disabled}
            placeholder="Describe what your function does..."
            minHeight="100%"
            maxHeight="100%"
            showExpandButton={false}
            className="h-full border-0 rounded-none"
          />
        </div>
      </div>
    </div>
  );
}
