"use client";

import {
  Check,
  FileAudio,
  FileCode,
  FileImage,
  FileText,
  FileType,
  Globe,
  PenLine,
} from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import type { NoteSummary } from "@/lib/api/types";
import { cn, formatDate } from "@/lib/utils";

const SOURCE_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  manual: PenLine,
  markdown: FileCode,
  text: FileText,
  pdf: FileType,
  docx: FileText,
  html: Globe,
  url: Globe,
  image: FileImage,
  audio: FileAudio,
};

function ImportanceDots({ value }: { value: number }) {
  return (
    <span className="flex gap-0.5" title={`Importance ${value}/5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <span
          key={i}
          className={cn(
            "h-1.5 w-1.5 rounded-full",
            i <= value ? "bg-primary" : "bg-border"
          )}
        />
      ))}
    </span>
  );
}

interface NoteRowProps {
  note: NoteSummary;
  /** Selection support (Notion-style multi-select). All optional — rows used
   * outside the notes list (dashboard, collections) stay plain links. */
  selectable?: boolean;
  selected?: boolean;
  selectionActive?: boolean;
  onToggleSelect?: () => void;
}

export function NoteRow({
  note,
  selectable = false,
  selected = false,
  selectionActive = false,
  onToggleSelect,
}: NoteRowProps) {
  const Icon = SOURCE_ICONS[note.source_type] ?? FileText;

  return (
    <Link
      href={`/notes/${note.id}`}
      onClick={(event) => {
        // While a selection is active, clicking rows extends the selection
        if (selectable && selectionActive) {
          event.preventDefault();
          onToggleSelect?.();
        }
      }}
      className={cn(
        "group/row flex items-center gap-3 rounded-lg border px-3 py-2.5 transition-colors",
        selected
          ? "border-primary/50 bg-accent"
          : "border-transparent hover:border-border hover:bg-card"
      )}
    >
      {selectable && (
        <button
          type="button"
          aria-label={selected ? "Deselect note" : "Select note"}
          onClick={(event) => {
            event.preventDefault();
            event.stopPropagation();
            onToggleSelect?.();
          }}
          className={cn(
            "flex h-4.5 w-4.5 shrink-0 items-center justify-center rounded border transition-all",
            selected
              ? "border-primary bg-primary text-primary-foreground"
              : "border-border bg-card opacity-0 hover:border-primary group-hover/row:opacity-100",
            selectionActive && "opacity-100"
          )}
          style={{ width: 18, height: 18 }}
        >
          {selected && <Check className="h-3 w-3" />}
        </button>
      )}
      <Icon className="h-4 w-4 shrink-0 text-muted-foreground" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="truncate font-medium">{note.title}</span>
          {note.is_draft && <Badge variant="warning">draft</Badge>}
          {note.status === "pending" || note.status === "processing" ? (
            <Badge variant="warning">processing</Badge>
          ) : note.status === "failed" ? (
            <Badge variant="destructive">failed</Badge>
          ) : null}
        </div>
        <div className="mt-0.5 flex items-center gap-2">
          {note.tags.slice(0, 4).map((tag) => (
            <Badge key={tag.id} variant="secondary" className="px-2 py-0">
              <span
                className="mr-1 inline-block h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: tag.color ?? "var(--muted-foreground)" }}
              />
              {tag.name}
            </Badge>
          ))}
        </div>
      </div>
      <ImportanceDots value={note.importance} />
      <span className="w-24 shrink-0 text-right text-xs text-muted-foreground">
        {formatDate(note.updated_at)}
      </span>
    </Link>
  );
}
