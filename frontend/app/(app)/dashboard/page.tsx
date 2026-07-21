"use client";

import { FolderOpen, Import, Plus, StickyNote, Tags } from "lucide-react";
import Link from "next/link";

import { NoteRow } from "@/components/notes/note-row";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useCollections, useNotes, useTags } from "@/lib/hooks";

function StatCard({
  label,
  value,
  icon: Icon,
  href,
}: {
  label: string;
  value: string;
  icon: React.ComponentType<{ className?: string }>;
  href: string;
}) {
  return (
    <Link href={href}>
      <Card className="transition-colors hover:border-ring/50">
        <CardContent className="flex items-center gap-4 p-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent text-accent-foreground">
            <Icon className="h-5 w-5" />
          </div>
          <div>
            <div className="text-2xl font-bold leading-tight">{value}</div>
            <div className="text-sm text-muted-foreground">{label}</div>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
}

export default function DashboardPage() {
  const notes = useNotes({}, 100);
  const tags = useTags();
  const collections = useCollections();

  const firstPage = notes.data?.pages[0];
  const noteCount = firstPage
    ? `${firstPage.items.length}${notes.data?.pages[0].next_cursor ? "+" : ""}`
    : "—";
  const recent = firstPage?.items.slice(0, 8) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Everything you know, in one place.
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            href="/import"
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            <Import className="h-4 w-4" /> Import
          </Link>
          <Link href="/notes/new" className={buttonVariants({ size: "sm" })}>
            <Plus className="h-4 w-4" /> New note
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Notes" value={noteCount} icon={StickyNote} href="/notes" />
        <StatCard
          label="Collections"
          value={collections.data ? String(collections.data.items.length) : "—"}
          icon={FolderOpen}
          href="/collections"
        />
        <StatCard
          label="Tags"
          value={tags.data ? String(tags.data.items.length) : "—"}
          icon={Tags}
          href="/tags"
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recent notes</CardTitle>
        </CardHeader>
        <CardContent>
          {notes.isLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : recent.length === 0 ? (
            <div className="py-10 text-center text-sm text-muted-foreground">
              No notes yet. Create your first note or import a document.
            </div>
          ) : (
            <div className="space-y-1">
              {recent.map((note) => (
                <NoteRow key={note.id} note={note} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
