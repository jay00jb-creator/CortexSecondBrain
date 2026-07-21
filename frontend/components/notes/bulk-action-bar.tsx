"use client";

import { CheckCheck, FolderPlus, Star, Tag as TagIcon, Trash2, X } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useBulkNotes, useCollections, useTags } from "@/lib/hooks";

interface BulkActionBarProps {
  selectedIds: string[];
  onDone: () => void; // clear selection after an action
  onClear: () => void;
}

export function BulkActionBar({ selectedIds, onDone, onClear }: BulkActionBarProps) {
  const bulk = useBulkNotes();
  const tags = useTags();
  const collections = useCollections();
  const [confirmDelete, setConfirmDelete] = useState(false);

  if (selectedIds.length === 0) return null;

  function run(payload: Omit<Parameters<typeof bulk.mutate>[0], "note_ids">) {
    bulk.mutate(
      { ...payload, note_ids: selectedIds } as Parameters<typeof bulk.mutate>[0],
      { onSuccess: onDone }
    );
  }

  return (
    <>
      <div className="fixed bottom-6 left-1/2 z-40 flex -translate-x-1/2 items-center gap-1.5 rounded-xl border border-border bg-card px-3 py-2 shadow-xl">
        <span className="pr-1 text-sm font-medium">
          {selectedIds.length} selected
        </span>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="secondary" size="sm" disabled={bulk.isPending}>
              <TagIcon /> Tag
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="center">
            <DropdownMenuLabel>Add tag</DropdownMenuLabel>
            {tags.data?.items.length ? (
              tags.data.items.map((tag) => (
                <DropdownMenuItem
                  key={tag.id}
                  onClick={() => run({ action: "add_tag", tag_id: tag.id })}
                >
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: tag.color ?? "var(--muted-foreground)" }}
                  />
                  {tag.name}
                </DropdownMenuItem>
              ))
            ) : (
              <DropdownMenuItem disabled>No tags yet</DropdownMenuItem>
            )}
          </DropdownMenuContent>
        </DropdownMenu>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="secondary" size="sm" disabled={bulk.isPending}>
              <FolderPlus /> Collection
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="center">
            <DropdownMenuLabel>Add to collection</DropdownMenuLabel>
            {collections.data?.items.length ? (
              collections.data.items.map((collection) => (
                <DropdownMenuItem
                  key={collection.id}
                  onClick={() =>
                    run({ action: "add_to_collection", collection_id: collection.id })
                  }
                >
                  {collection.icon} {collection.name}
                </DropdownMenuItem>
              ))
            ) : (
              <DropdownMenuItem disabled>No collections yet</DropdownMenuItem>
            )}
          </DropdownMenuContent>
        </DropdownMenu>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="secondary" size="sm" disabled={bulk.isPending}>
              <Star /> Importance
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="center">
            {[1, 2, 3, 4, 5].map((level) => (
              <DropdownMenuItem
                key={level}
                onClick={() => run({ action: "set_importance", importance: level })}
              >
                {"●".repeat(level)}
                {"○".repeat(5 - level)} {level}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>

        <Button
          variant="secondary"
          size="sm"
          disabled={bulk.isPending}
          onClick={() => run({ action: "publish" })}
          title="Publish any selected drafts"
        >
          <CheckCheck /> Publish
        </Button>

        <Button
          variant="destructive"
          size="sm"
          disabled={bulk.isPending}
          onClick={() => setConfirmDelete(true)}
        >
          <Trash2 /> Delete
        </Button>

        <Button variant="ghost" size="icon" onClick={onClear} aria-label="Clear selection">
          <X />
        </Button>
      </div>

      <Dialog open={confirmDelete} onOpenChange={setConfirmDelete}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete {selectedIds.length} notes?</DialogTitle>
            <DialogDescription>
              They will be removed from your workspace, along with their place in search
              and chat answers.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmDelete(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={bulk.isPending}
              onClick={() =>
                run({ action: "delete" })
              }
            >
              Delete notes
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
