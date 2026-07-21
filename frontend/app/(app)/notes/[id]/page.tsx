"use client";

import { Check, Loader2, Trash2 } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { NoteEditor } from "@/components/editor/note-editor";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useCreateTag,
  useDeleteNote,
  useEnrichment,
  useNote,
  useNoteVersions,
  useTags,
  useUpdateNote,
} from "@/lib/hooks";
import { cn, formatDateTime } from "@/lib/utils";

export default function NoteDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  const noteQuery = useNote(id, false);
  const processing =
    noteQuery.data?.status === "pending" || noteQuery.data?.status === "processing";
  // Poll while the ingestion pipeline is still working on this note
  const polledQuery = useNote(id, processing);
  const note = polledQuery.data ?? noteQuery.data;

  const update = useUpdateNote(id);
  const deleteNote = useDeleteNote();
  const versions = useNoteVersions(id);
  const tags = useTags();
  const createTag = useCreateTag();
  const enrichment = useEnrichment(id, (noteQuery.data ?? polledQuery.data)?.status === "ready");

  const [title, setTitle] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const [newTag, setNewTag] = useState("");
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const effectiveTitle = title ?? note?.title ?? "";

  const scheduleSave = useCallback(
    (patch: { title?: string; content_md?: string }) => {
      setDirty(true);
      if (saveTimer.current) clearTimeout(saveTimer.current);
      saveTimer.current = setTimeout(() => {
        update.mutate(patch, { onSuccess: () => setDirty(false) });
      }, 1500);
    },
    [update]
  );

  useEffect(() => () => {
    if (saveTimer.current) clearTimeout(saveTimer.current);
  }, []);

  if (noteQuery.isLoading) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (!note) {
    return <div className="py-16 text-center text-muted-foreground">Note not found.</div>;
  }

  const noteTagIds = new Set(note.tags.map((t) => t.id));

  function toggleTag(tagId: string) {
    const next = noteTagIds.has(tagId)
      ? note!.tags.filter((t) => t.id !== tagId).map((t) => t.id)
      : [...note!.tags.map((t) => t.id), tagId];
    update.mutate({ tag_ids: next } as Parameters<typeof update.mutate>[0]);
  }

  function addNewTag() {
    const name = newTag.trim();
    if (!name) return;
    createTag.mutate(
      { name },
      {
        onSuccess: (tag) => {
          setNewTag("");
          update.mutate({
            tag_ids: [...note!.tags.map((t) => t.id), tag.id],
          } as Parameters<typeof update.mutate>[0]);
        },
      }
    );
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 lg:flex-row">
      <div className="min-w-0 flex-1 space-y-3">
        {processing && (
          <div className="flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-600 dark:text-amber-400">
            <Loader2 className="h-4 w-4 animate-spin" />
            Extracting content from your document — this page refreshes automatically.
          </div>
        )}
        {note.status === "failed" && (
          <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-2.5 text-sm text-destructive">
            Processing failed for this document. You can still edit it manually.
          </div>
        )}
        {note.is_draft && (
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-primary/40 bg-accent px-4 py-2.5 text-sm text-accent-foreground">
            <span className="font-medium">
              Agent draft — review it, then publish to add it to your knowledge base.
            </span>
            <span className="ml-auto flex gap-2">
              <Button
                size="sm"
                onClick={() => update.mutate({ is_draft: false } as Parameters<typeof update.mutate>[0])}
                disabled={update.isPending}
              >
                Publish
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => deleteNote.mutate(id, { onSuccess: () => router.push("/notes") })}
              >
                Discard
              </Button>
            </span>
          </div>
        )}

        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-muted-foreground">
            {dirty || update.isPending ? (
              "Saving…"
            ) : (
              <span className="flex items-center gap-1">
                <Check className="h-3 w-3" /> Saved
              </span>
            )}
          </span>
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="ghost" size="icon" aria-label="Delete note">
                <Trash2 className="text-destructive" />
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Delete this note?</DialogTitle>
                <DialogDescription>
                  &ldquo;{note.title}&rdquo; will be moved out of your workspace. This
                  cannot be undone from the UI.
                </DialogDescription>
              </DialogHeader>
              <div className="flex justify-end gap-2">
                <Button
                  variant="destructive"
                  onClick={() =>
                    deleteNote.mutate(id, { onSuccess: () => router.push("/notes") })
                  }
                  disabled={deleteNote.isPending}
                >
                  Delete note
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </div>

        <Input
          value={effectiveTitle}
          onChange={(e) => {
            setTitle(e.target.value);
            scheduleSave({ title: e.target.value });
          }}
          className="border-none bg-transparent px-1 text-3xl font-bold shadow-none focus-visible:ring-0"
        />

        {!processing && (
          <NoteEditor
            key={note.status} // remount when processing completes so extracted content loads
            initialMarkdown={note.content_md}
            onChange={(markdown) => scheduleSave({ content_md: markdown })}
          />
        )}
      </div>

      <aside className="w-full shrink-0 space-y-5 lg:w-64">
        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            AI Insights
          </h3>
          {!enrichment.data || enrichment.data.status === "pending" || enrichment.data.status === "running" ? (
            <p className="text-xs text-muted-foreground">
              {note.status === "ready" ? "Enriching with your local model…" : "Waiting for content…"}
            </p>
          ) : enrichment.data.status === "failed" ? (
            <p className="text-xs text-destructive">
              Enrichment unavailable — is Ollama running?
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              {enrichment.data.summary && (
                <p className="leading-relaxed text-muted-foreground">{enrichment.data.summary}</p>
              )}
              {enrichment.data.category && (
                <Badge variant="secondary">{enrichment.data.category}</Badge>
              )}
              {!!enrichment.data.keywords?.length && (
                <div className="flex flex-wrap gap-1">
                  {enrichment.data.keywords.map((keyword) => (
                    <Badge key={keyword} variant="outline">{keyword}</Badge>
                  ))}
                </div>
              )}
              {!!enrichment.data.action_items?.length && (
                <div>
                  <div className="mb-1 font-semibold text-foreground">Action items</div>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                    {enrichment.data.action_items.map((item, i) => (
                      <li key={i}>
                        {item.text}
                        {item.due_date ? ` (due ${item.due_date})` : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {!!enrichment.data.questions?.length && (
                <div>
                  <div className="mb-1 font-semibold text-foreground">Answers</div>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                    {enrichment.data.questions.map((question, i) => (
                      <li key={i}>{question}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </section>

        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Importance
          </h3>
          <div className="flex gap-1">
            {[1, 2, 3, 4, 5].map((level) => (
              <button
                key={level}
                onClick={() => update.mutate({ importance: level })}
                className={cn(
                  "h-7 w-7 rounded-md border text-xs font-medium transition-colors",
                  note.importance >= level
                    ? "border-primary bg-primary/15 text-primary"
                    : "border-border text-muted-foreground hover:bg-muted"
                )}
                aria-label={`Set importance to ${level}`}
              >
                {level}
              </button>
            ))}
          </div>
        </section>

        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Tags
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {tags.data?.items.map((tag) => (
              <button key={tag.id} onClick={() => toggleTag(tag.id)}>
                <Badge variant={noteTagIds.has(tag.id) ? "default" : "outline"}>
                  {tag.name}
                </Badge>
              </button>
            ))}
          </div>
          <div className="mt-2 flex gap-1.5">
            <Input
              placeholder="New tag"
              value={newTag}
              onChange={(e) => setNewTag(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && addNewTag()}
              className="h-8 text-xs"
            />
            <Button size="sm" variant="secondary" onClick={addNewTag}>
              Add
            </Button>
          </div>
        </section>

        <section className="space-y-1 text-xs text-muted-foreground">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide">Info</h3>
          <div>Source: {note.source_type}</div>
          {note.source_url && (
            <div className="truncate">
              URL:{" "}
              <a
                href={note.source_url}
                target="_blank"
                rel="noreferrer"
                className="text-primary hover:underline"
              >
                {note.source_url}
              </a>
            </div>
          )}
          <div>Created: {formatDateTime(note.created_at)}</div>
          <div>Updated: {formatDateTime(note.updated_at)}</div>
          {note.attachments.length > 0 && (
            <div>Attachment: {note.attachments[0].filename}</div>
          )}
        </section>

        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Versions
          </h3>
          <div className="space-y-1 text-xs text-muted-foreground">
            {versions.data?.items.slice(0, 8).map((version) => (
              <div key={version.version} className="flex justify-between">
                <span>v{version.version}</span>
                <span>{formatDateTime(version.created_at)}</span>
              </div>
            ))}
          </div>
        </section>
      </aside>
    </div>
  );
}
