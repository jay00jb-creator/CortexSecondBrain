/** Notion-style "/" command menu for TipTap.
 *
 * Implemented with @tiptap/suggestion and a small vanilla-DOM popup (no
 * positioning library needed). Keyboard: ↑/↓ navigate, Enter selects, Esc closes.
 */

import { Extension, type Editor, type Range } from "@tiptap/core";
import Suggestion, { type SuggestionProps } from "@tiptap/suggestion";

interface CommandItem {
  title: string;
  hint: string;
  icon: string;
  keywords: string;
  command: (args: { editor: Editor; range: Range }) => void;
}

const ITEMS: CommandItem[] = [
  {
    title: "Text", hint: "Plain paragraph", icon: "¶", keywords: "paragraph plain",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).setParagraph().run(),
  },
  {
    title: "Heading 1", hint: "Large section heading", icon: "H1", keywords: "h1 title",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).setNode("heading", { level: 1 }).run(),
  },
  {
    title: "Heading 2", hint: "Medium section heading", icon: "H2", keywords: "h2 subtitle",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).setNode("heading", { level: 2 }).run(),
  },
  {
    title: "Heading 3", hint: "Small section heading", icon: "H3", keywords: "h3",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).setNode("heading", { level: 3 }).run(),
  },
  {
    title: "Bullet list", hint: "Simple bulleted list", icon: "•", keywords: "ul unordered",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).toggleBulletList().run(),
  },
  {
    title: "Numbered list", hint: "Ordered list", icon: "1.", keywords: "ol ordered",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).toggleOrderedList().run(),
  },
  {
    title: "To-do list", hint: "Checkboxes to track tasks", icon: "☑", keywords: "task todo checkbox",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).toggleTaskList().run(),
  },
  {
    title: "Table", hint: "3×3 table with header row", icon: "▦", keywords: "table grid rows columns",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range)
        .insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run(),
  },
  {
    title: "Quote", hint: "Blockquote", icon: "❝", keywords: "quote blockquote cite",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).toggleBlockquote().run(),
  },
  {
    title: "Code block", hint: "Monospaced code", icon: "</>", keywords: "code snippet pre",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).toggleCodeBlock().run(),
  },
  {
    title: "Divider", hint: "Horizontal rule", icon: "―", keywords: "hr divider separator rule",
    command: ({ editor, range }) =>
      editor.chain().focus().deleteRange(range).setHorizontalRule().run(),
  },
];

class SlashMenu {
  private element: HTMLDivElement;
  private selectedIndex = 0;
  private props: SuggestionProps<CommandItem>;

  constructor(props: SuggestionProps<CommandItem>) {
    this.props = props;
    this.element = document.createElement("div");
    this.element.className = "slash-menu";
    document.body.appendChild(this.element);
    this.render();
  }

  update(props: SuggestionProps<CommandItem>) {
    this.props = props;
    if (this.selectedIndex >= props.items.length) this.selectedIndex = 0;
    this.render();
  }

  onKeyDown(event: KeyboardEvent): boolean {
    const count = this.props.items.length;
    if (!count) return false;
    if (event.key === "ArrowDown") {
      this.selectedIndex = (this.selectedIndex + 1) % count;
      this.render();
      return true;
    }
    if (event.key === "ArrowUp") {
      this.selectedIndex = (this.selectedIndex - 1 + count) % count;
      this.render();
      return true;
    }
    if (event.key === "Enter") {
      this.select(this.selectedIndex);
      return true;
    }
    return false;
  }

  private select(index: number) {
    const item = this.props.items[index];
    if (item) this.props.command(item);
  }

  private render() {
    const rect = this.props.clientRect?.();
    if (rect) {
      const menuHeight = Math.min(this.props.items.length, 8) * 46 + 12;
      const below = rect.bottom + menuHeight < window.innerHeight;
      this.element.style.left = `${Math.min(rect.left, window.innerWidth - 280)}px`;
      this.element.style.top = below ? `${rect.bottom + 4}px` : `${rect.top - menuHeight - 4}px`;
    }
    this.element.innerHTML = "";
    if (this.props.items.length === 0) {
      const empty = document.createElement("div");
      empty.className = "slash-menu-empty";
      empty.textContent = "No matching blocks";
      this.element.appendChild(empty);
      return;
    }
    this.props.items.forEach((item, index) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "slash-menu-item" + (index === this.selectedIndex ? " is-selected" : "");
      row.innerHTML =
        `<span class="slash-menu-icon">${item.icon}</span>` +
        `<span><span class="slash-menu-title">${item.title}</span>` +
        `<span class="slash-menu-hint">${item.hint}</span></span>`;
      // mousedown (not click) so the editor selection isn't lost first
      row.addEventListener("mousedown", (event) => {
        event.preventDefault();
        this.select(index);
      });
      this.element.appendChild(row);
    });
  }

  destroy() {
    this.element.remove();
  }
}

export const SlashCommand = Extension.create({
  name: "slashCommand",

  addProseMirrorPlugins() {
    return [
      Suggestion<CommandItem>({
        editor: this.editor,
        char: "/",
        allowSpaces: false,
        items: ({ query }) =>
          ITEMS.filter((item) =>
            (item.title + " " + item.keywords).toLowerCase().includes(query.toLowerCase())
          ),
        command: ({ editor, range, props }) => props.command({ editor, range }),
        render: () => {
          let menu: SlashMenu | null = null;
          return {
            onStart: (props) => {
              menu = new SlashMenu(props);
            },
            onUpdate: (props) => menu?.update(props),
            onKeyDown: ({ event }) => {
              if (event.key === "Escape") {
                menu?.destroy();
                menu = null;
                return true;
              }
              return menu?.onKeyDown(event) ?? false;
            },
            onExit: () => {
              menu?.destroy();
              menu = null;
            },
          };
        },
      }),
    ];
  },
});
