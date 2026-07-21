"use client";

import { Search as SearchIcon, Sparkles, Type } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useSearch } from "@/lib/hooks";
import { cn, formatDate } from "@/lib/utils";

const MODES = [
  { id: "hybrid", label: "Hybrid" },
  { id: "vector", label: "Semantic" },
  { id: "keyword", label: "Keyword" },
] as const;

function SearchPageInner() {
  const router = useRouter();
  const params = useSearchParams();
  const initialQuery = params.get("q") ?? "";
  const [input, setInput] = useState(initialQuery);
  const [mode, setMode] = useState<"hybrid" | "vector" | "keyword">("hybrid");
  const query = params.get("q") ?? "";

  const search = useSearch(query, mode);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    router.replace(`/search?q=${encodeURIComponent(input.trim())}`);
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Search</h1>
        <p className="text-sm text-muted-foreground">
          Ask in your own words — hybrid search understands meaning, not just keywords.
        </p>
      </div>

      <form onSubmit={submit} className="relative">
        <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          autoFocus
          placeholder="e.g. that article about vector databases I saved last month"
          className="h-11 pl-9 text-base"
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
      </form>

      <div className="flex items-center gap-2">
        {MODES.map((m) => (
          <button
            key={m.id}
            onClick={() => setMode(m.id)}
            className={cn(
              "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
              mode === m.id
                ? "border-primary bg-primary/10 text-primary"
                : "border-border text-muted-foreground hover:bg-muted"
            )}
          >
            {m.label}
          </button>
        ))}
        {search.data?.mode_used === "keyword_fallback" && (
          <Badge variant="warning">semantic unavailable — keyword only</Badge>
        )}
      </div>

      {search.isLoading && query ? (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : search.data && search.data.items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border py-16 text-center text-sm text-muted-foreground">
          Nothing matched. Notes are searchable moments after their AI processing finishes.
        </div>
      ) : (
        <div className="space-y-3">
          {search.data?.items.map((hit) => (
            <Link
              key={`${hit.note_id}-${hit.chunk_id}`}
              href={`/notes/${hit.note_id}`}
              className="block rounded-xl border border-border bg-card p-4 transition-colors hover:border-ring/60"
            >
              <div className="flex items-center gap-2">
                <span className="font-semibold">{hit.title}</span>
                <span className="ml-auto flex items-center gap-1">
                  {hit.matched_by.includes("vector") && (
                    <span title="semantic match">
                      <Sparkles className="h-3.5 w-3.5 text-primary" />
                    </span>
                  )}
                  {hit.matched_by.includes("keyword") && (
                    <span title="keyword match">
                      <Type className="h-3.5 w-3.5 text-muted-foreground" />
                    </span>
                  )}
                </span>
              </div>
              {hit.heading_path && (
                <div className="mt-0.5 text-xs text-muted-foreground">{hit.heading_path}</div>
              )}
              <p className="mt-1.5 line-clamp-3 text-sm text-muted-foreground">{hit.snippet}</p>
              <div className="mt-2 flex items-center gap-3 text-xs text-muted-foreground">
                <span>{hit.source_type}</span>
                <span>{formatDate(hit.updated_at)}</span>
                <span className="ml-auto">score {hit.score.toFixed(3)}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense>
      <SearchPageInner />
    </Suspense>
  );
}
