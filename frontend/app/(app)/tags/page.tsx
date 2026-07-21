"use client";

import { Check, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import type { Tag } from "@/lib/api/types";
import { useCreateTag, useDeleteTag, useTags, useUpdateTag } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const PALETTE = [
  "#ef4444", "#f97316", "#eab308", "#22c55e",
  "#06b6d4", "#3b82f6", "#8b5cf6", "#ec4899",
];

function TagRowItem({ tag }: { tag: Tag }) {
  const update = useUpdateTag();
  const deleteTag = useDeleteTag();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(tag.name);
  const [confirmOpen, setConfirmOpen] = useState(false);

  function commitRename() {
    if (name.trim() && name !== tag.name) {
      update.mutate({ id: tag.id, name: name.trim() });
    }
    setEditing(false);
  }

  return (
    <div className="flex items-center gap-3 rounded-lg px-3 py-2 hover:bg-muted/60">
      <span
        className="h-3 w-3 shrink-0 rounded-full"
        style={{ backgroundColor: tag.color ?? "var(--muted-foreground)" }}
      />
      {editing ? (
        <div className="flex flex-1 items-center gap-2">
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && commitRename()}
            className="h-8 max-w-48"
            autoFocus
          />
          <Button size="icon" variant="ghost" onClick={commitRename} aria-label="Save name">
            <Check className="h-4 w-4" />
          </Button>
        </div>
      ) : (
        <button
          className="flex-1 text-left text-sm font-medium hover:underline"
          onClick={() => setEditing(true)}
          title="Click to rename"
        >
          {tag.name}
        </button>
      )}

      <div className="flex gap-1">
        {PALETTE.map((color) => (
          <button
            key={color}
            className={cn(
              "h-4 w-4 rounded-full border transition-transform hover:scale-110",
              tag.color === color ? "border-foreground" : "border-transparent"
            )}
            style={{ backgroundColor: color }}
            onClick={() => update.mutate({ id: tag.id, color })}
            aria-label={`Set color ${color}`}
          />
        ))}
      </div>

      <span className="w-16 text-right text-xs text-muted-foreground">
        {tag.note_count ?? 0} notes
      </span>

      <Button
        size="icon"
        variant="ghost"
        aria-label="Delete tag"
        onClick={() => setConfirmOpen(true)}
      >
        <Trash2 className="h-4 w-4 text-destructive" />
      </Button>
      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete tag &ldquo;{tag.name}&rdquo;?</DialogTitle>
            <DialogDescription>
              It will be removed from {tag.note_count ?? 0} notes. The notes themselves are
              untouched.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end">
            <Button
              variant="destructive"
              onClick={() =>
                deleteTag.mutate(tag.id, {
                  onSuccess: () => {
                    setConfirmOpen(false);
                    toast.success("Tag deleted");
                  },
                })
              }
            >
              Delete tag
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function TagsPage() {
  const tags = useTags();
  const create = useCreateTag();
  const [newName, setNewName] = useState("");

  function onCreate() {
    if (!newName.trim()) return;
    create.mutate(
      { name: newName.trim(), color: PALETTE[Math.floor(Math.random() * PALETTE.length)] },
      { onSuccess: () => setNewName("") }
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-2xl font-bold">Tags</h1>

      <div className="flex gap-2">
        <Input
          placeholder="New tag name…"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && onCreate()}
          className="max-w-xs"
        />
        <Button onClick={onCreate} disabled={create.isPending}>
          <Plus /> Add
        </Button>
      </div>

      <Card>
        <CardContent className="p-2">
          {tags.isLoading ? (
            <div className="space-y-2 p-2">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </div>
          ) : tags.data?.items.length === 0 ? (
            <div className="py-12 text-center text-sm text-muted-foreground">
              No tags yet — add one above.
            </div>
          ) : (
            <div className="divide-y divide-border/60">
              {tags.data?.items.map((tag) => (
                <TagRowItem key={tag.id} tag={tag} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
