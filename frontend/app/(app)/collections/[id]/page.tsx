"use client";

import { Plus, Trash2, X } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { NoteRow } from "@/components/notes/note-row";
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
  useAddNoteToCollection,
  useCollection,
  useDeleteCollection,
  useNotes,
  useRemoveNoteFromCollection,
} from "@/lib/hooks";

export default function CollectionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  const collection = useCollection(id);
  const notesInCollection = useNotes({ collection_id: id });
  const deleteCollection = useDeleteCollection();
  const addNote = useAddNoteToCollection(id);
  const removeNote = useRemoveNoteFromCollection(id);

  const [pickerOpen, setPickerOpen] = useState(false);
  const [search, setSearch] = useState("");
  const candidates = useNotes({ q: search || undefined }, 10);

  const items = notesInCollection.data?.pages.flatMap((p) => p.items) ?? [];
  const inCollection = new Set(items.map((n) => n.id));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold">
            <span>{collection.data?.icon}</span>
            {collection.data?.name ?? "…"}
          </h1>
          {collection.data?.description && (
            <p className="text-sm text-muted-foreground">{collection.data.description}</p>
          )}
        </div>
        <div className="flex gap-2">
          <Dialog open={pickerOpen} onOpenChange={setPickerOpen}>
            <DialogTrigger asChild>
              <Button size="sm" variant="secondary">
                <Plus /> Add note
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Add notes to collection</DialogTitle>
                <DialogDescription>Search your notes and add them.</DialogDescription>
              </DialogHeader>
              <Input
                placeholder="Search notes…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                autoFocus
              />
              <div className="mt-3 max-h-64 space-y-1 overflow-y-auto">
                {candidates.data?.pages[0]?.items
                  .filter((n) => !inCollection.has(n.id))
                  .map((note) => (
                    <button
                      key={note.id}
                      className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm hover:bg-muted"
                      onClick={() =>
                        addNote.mutate(note.id, {
                          onSuccess: () => toast.success(`Added "${note.title}"`),
                        })
                      }
                    >
                      <span className="truncate">{note.title}</span>
                      <Plus className="h-4 w-4 shrink-0 text-muted-foreground" />
                    </button>
                  ))}
              </div>
            </DialogContent>
          </Dialog>

          <Dialog>
            <DialogTrigger asChild>
              <Button size="sm" variant="ghost" aria-label="Delete collection">
                <Trash2 className="text-destructive" />
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Delete this collection?</DialogTitle>
                <DialogDescription>
                  Notes inside it are not deleted — only the grouping is removed.
                </DialogDescription>
              </DialogHeader>
              <div className="flex justify-end">
                <Button
                  variant="destructive"
                  onClick={() =>
                    deleteCollection.mutate(id, {
                      onSuccess: () => router.push("/collections"),
                    })
                  }
                >
                  Delete collection
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {notesInCollection.isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border py-16 text-center text-sm text-muted-foreground">
          This collection is empty. Add some notes to it.
        </div>
      ) : (
        <div className="space-y-1">
          {items.map((note) => (
            <div key={note.id} className="group flex items-center gap-1">
              <div className="min-w-0 flex-1">
                <NoteRow note={note} />
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="opacity-0 transition-opacity group-hover:opacity-100"
                aria-label="Remove from collection"
                onClick={() => removeNote.mutate(note.id)}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
