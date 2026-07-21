"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { NoteEditor } from "@/components/editor/note-editor";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCreateNote } from "@/lib/hooks";

export default function NewNotePage() {
  const router = useRouter();
  const createNote = useCreateNote();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");

  function onSave() {
    if (!title.trim()) {
      toast.error("Give your note a title first.");
      return;
    }
    createNote.mutate(
      { title: title.trim(), content_md: content },
      {
        onSuccess: (note) => {
          toast.success("Note created");
          router.replace(`/notes/${note.id}`);
        },
      }
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-lg font-semibold text-muted-foreground">New note</h1>
        <Button size="sm" onClick={onSave} disabled={createNote.isPending}>
          {createNote.isPending ? "Saving…" : "Save"}
        </Button>
      </div>
      <Input
        placeholder="Untitled"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        className="border-none bg-transparent px-1 text-3xl font-bold shadow-none focus-visible:ring-0"
      />
      <NoteEditor initialMarkdown="" onChange={setContent} />
    </div>
  );
}
