"use client";

import { CheckSquare, Plus } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { BulkActionBar } from "@/components/notes/bulk-action-bar";
import { NoteRow } from "@/components/notes/note-row";
import { Button, buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useNotes, useTags } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const SOURCE_TYPES = ["manual", "markdown", "text", "pdf", "docx", "html", "url"];
const STATUSES = ["ready", "pending", "processing", "failed"];

function NotesPageInner() {
  const searchParams = useSearchParams();
  const q = searchParams.get("q") ?? undefined;
  const [tagId, setTagId] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [status, setStatus] = useState("");
  const [drafts, setDrafts] = useState("include");

  const tags = useTags();
  const notes = useNotes({
    q,
    tag_id: tagId || undefined,
    source_type: sourceType || undefined,
    status: status || undefined,
    drafts,
  });

  const items = notes.data?.pages.flatMap((p) => p.items) ?? [];

  // --- Multi-select (Notion-style) ---
  const [selected, setSelected] = useState<Set<string>>(new Set());
  useEffect(() => {
    setSelected(new Set()); // selection doesn't survive filter/search changes
  }, [q, tagId, sourceType, status, drafts]);

  function toggleSelect(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  const allLoadedSelected = items.length > 0 && items.every((n) => selected.has(n.id));

  const selectClass =
    "h-9 rounded-md border border-input bg-card px-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Notes</h1>
          {q && (
            <p className="text-sm text-muted-foreground">
              Search results for &ldquo;{q}&rdquo;
            </p>
          )}
        </div>
        <Link href="/notes/new" className={buttonVariants({ size: "sm" })}>
          <Plus className="h-4 w-4" /> New note
        </Link>
      </div>

      <div className="flex flex-wrap gap-2">
        <select className={selectClass} value={tagId} onChange={(e) => setTagId(e.target.value)}>
          <option value="">All tags</option>
          {tags.data?.items.map((tag) => (
            <option key={tag.id} value={tag.id}>
              {tag.name}
            </option>
          ))}
        </select>
        <select
          className={selectClass}
          value={sourceType}
          onChange={(e) => setSourceType(e.target.value)}
        >
          <option value="">All sources</option>
          {SOURCE_TYPES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <select className={selectClass} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Any status</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <select className={selectClass} value={drafts} onChange={(e) => setDrafts(e.target.value)}>
          <option value="include">Notes + drafts</option>
          <option value="exclude">Published only</option>
          <option value="only">Drafts only</option>
        </select>
        {items.length > 0 && (
          <Button
            variant="ghost"
            size="sm"
            className="ml-auto"
            onClick={() =>
              setSelected(allLoadedSelected ? new Set() : new Set(items.map((n) => n.id)))
            }
          >
            <CheckSquare className="h-4 w-4" />
            {allLoadedSelected ? "Deselect all" : "Select all"}
          </Button>
        )}
      </div>

      {notes.isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border py-16 text-center">
          <p className="text-sm text-muted-foreground">
            {q ? "Nothing matched your search." : "No notes yet."}
          </p>
          {!q && (
            <Link
              href="/notes/new"
              className={cn(buttonVariants({ size: "sm" }), "mt-4")}
            >
              Create your first note
            </Link>
          )}
        </div>
      ) : (
        <div className="space-y-1">
          {items.map((note) => (
            <NoteRow
              key={note.id}
              note={note}
              selectable
              selected={selected.has(note.id)}
              selectionActive={selected.size > 0}
              onToggleSelect={() => toggleSelect(note.id)}
            />
          ))}
          {notes.hasNextPage && (
            <div className="pt-3 text-center">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => notes.fetchNextPage()}
                disabled={notes.isFetchingNextPage}
              >
                {notes.isFetchingNextPage ? "Loading…" : "Load more"}
              </Button>
            </div>
          )}
        </div>
      )}

      <BulkActionBar
        selectedIds={[...selected]}
        onDone={() => setSelected(new Set())}
        onClear={() => setSelected(new Set())}
      />
    </div>
  );
}

export default function NotesPage() {
  return (
    <Suspense>
      <NotesPageInner />
    </Suspense>
  );
}
