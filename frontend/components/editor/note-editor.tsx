"use client";

import Link from "@tiptap/extension-link";
import Placeholder from "@tiptap/extension-placeholder";
import Table from "@tiptap/extension-table";
import TableCell from "@tiptap/extension-table-cell";
import TableHeader from "@tiptap/extension-table-header";
import TableRow from "@tiptap/extension-table-row";
import TaskItem from "@tiptap/extension-task-item";
import TaskList from "@tiptap/extension-task-list";
import { BubbleMenu, EditorContent, useEditor, type Editor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import {
  Bold,
  Code,
  Italic,
  Link2,
  List,
  ListOrdered,
  Quote,
  Strikethrough,
  Trash2,
} from "lucide-react";
import { useEffect } from "react";
import { Markdown } from "tiptap-markdown";

import { SlashCommand } from "@/components/editor/slash-command";
import { cn } from "@/lib/utils";

interface NoteEditorProps {
  initialMarkdown: string;
  onChange: (markdown: string) => void;
}

function MenuButton({
  onClick,
  active,
  label,
  children,
}: {
  onClick: () => void;
  active?: boolean;
  label: string;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onMouseDown={(e) => {
        e.preventDefault();
        onClick();
      }}
      className={cn(
        "flex h-7 w-7 items-center justify-center rounded text-sm transition-colors",
        active ? "bg-primary/15 text-primary" : "text-muted-foreground hover:bg-muted"
      )}
    >
      {children}
    </button>
  );
}

/** Contextual controls shown while the caret is inside a table. */
function TableToolbar({ editor }: { editor: Editor }) {
  const action = (fn: () => void) => () => fn();
  const buttonClass =
    "rounded border border-border bg-card px-2 py-1 text-xs text-muted-foreground hover:bg-muted";
  return (
    <div className="sticky top-14 z-10 mb-2 flex flex-wrap items-center gap-1.5 rounded-lg border border-border bg-card/95 p-1.5 backdrop-blur">
      <span className="px-1 text-xs font-medium text-muted-foreground">Table:</span>
      <button className={buttonClass} onClick={action(() => editor.chain().focus().addRowAfter().run())}>
        + Row
      </button>
      <button className={buttonClass} onClick={action(() => editor.chain().focus().addColumnAfter().run())}>
        + Column
      </button>
      <button className={buttonClass} onClick={action(() => editor.chain().focus().deleteRow().run())}>
        − Row
      </button>
      <button className={buttonClass} onClick={action(() => editor.chain().focus().deleteColumn().run())}>
        − Column
      </button>
      <button
        className={buttonClass}
        onClick={action(() => editor.chain().focus().toggleHeaderRow().run())}
      >
        Header row
      </button>
      <button
        className={cn(buttonClass, "text-destructive")}
        onClick={action(() => editor.chain().focus().deleteTable().run())}
      >
        <Trash2 className="inline h-3 w-3" /> Table
      </button>
    </div>
  );
}

export function NoteEditor({ initialMarkdown, onChange }: NoteEditorProps) {
  const editor = useEditor({
    extensions: [
      StarterKit,
      Markdown.configure({ html: false, linkify: true, transformPastedText: true }),
      Link.configure({ openOnClick: false, autolink: true }),
      Placeholder.configure({
        placeholder: "Type '/' for commands, or just start writing…",
        includeChildren: false,
      }),
      TaskList,
      TaskItem.configure({ nested: true }),
      Table.configure({ resizable: false, allowTableNodeSelection: true }),
      TableRow,
      TableHeader,
      TableCell,
      SlashCommand,
    ],
    content: initialMarkdown,
    immediatelyRender: false,
    editorProps: {
      attributes: { class: "tiptap max-w-none px-1 py-2" },
    },
    onUpdate: ({ editor }) => {
      onChange(editor.storage.markdown.getMarkdown());
    },
  });

  // When a processing note becomes ready, its content arrives after mount.
  useEffect(() => {
    if (!editor) return;
    const current = editor.storage.markdown.getMarkdown();
    if (initialMarkdown && current !== initialMarkdown && current.trim() === "") {
      editor.commands.setContent(initialMarkdown);
    }
  }, [initialMarkdown, editor]);

  function setLink() {
    if (!editor) return;
    const existing = editor.getAttributes("link").href as string | undefined;
    const url = window.prompt("Link URL", existing ?? "https://");
    if (url === null) return;
    if (url === "" || url === "https://") {
      editor.chain().focus().unsetLink().run();
    } else {
      editor.chain().focus().setLink({ href: url }).run();
    }
  }

  return (
    <div>
      {editor && (
        <BubbleMenu
          editor={editor}
          tippyOptions={{ duration: 100, maxWidth: "none" }}
          shouldShow={({ editor, state }) =>
            !state.selection.empty && !editor.isActive("codeBlock")
          }
        >
          <div className="flex items-center gap-0.5 rounded-lg border border-border bg-card p-1 shadow-lg">
            <MenuButton label="Bold" active={editor.isActive("bold")}
              onClick={() => editor.chain().focus().toggleBold().run()}>
              <Bold className="h-3.5 w-3.5" />
            </MenuButton>
            <MenuButton label="Italic" active={editor.isActive("italic")}
              onClick={() => editor.chain().focus().toggleItalic().run()}>
              <Italic className="h-3.5 w-3.5" />
            </MenuButton>
            <MenuButton label="Strikethrough" active={editor.isActive("strike")}
              onClick={() => editor.chain().focus().toggleStrike().run()}>
              <Strikethrough className="h-3.5 w-3.5" />
            </MenuButton>
            <MenuButton label="Inline code" active={editor.isActive("code")}
              onClick={() => editor.chain().focus().toggleCode().run()}>
              <Code className="h-3.5 w-3.5" />
            </MenuButton>
            <span className="mx-0.5 h-4 w-px bg-border" />
            <MenuButton label="Heading 2" active={editor.isActive("heading", { level: 2 })}
              onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}>
              <span className="text-xs font-bold">H2</span>
            </MenuButton>
            <MenuButton label="Bullet list" active={editor.isActive("bulletList")}
              onClick={() => editor.chain().focus().toggleBulletList().run()}>
              <List className="h-3.5 w-3.5" />
            </MenuButton>
            <MenuButton label="Numbered list" active={editor.isActive("orderedList")}
              onClick={() => editor.chain().focus().toggleOrderedList().run()}>
              <ListOrdered className="h-3.5 w-3.5" />
            </MenuButton>
            <MenuButton label="Quote" active={editor.isActive("blockquote")}
              onClick={() => editor.chain().focus().toggleBlockquote().run()}>
              <Quote className="h-3.5 w-3.5" />
            </MenuButton>
            <MenuButton label="Link" active={editor.isActive("link")} onClick={setLink}>
              <Link2 className="h-3.5 w-3.5" />
            </MenuButton>
          </div>
        </BubbleMenu>
      )}
      {editor?.isActive("table") && <TableToolbar editor={editor} />}
      <EditorContent editor={editor} />
    </div>
  );
}
