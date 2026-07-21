"use client";

import { CheckCircle2, FileUp, Globe, Loader2, XCircle } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api/client";
import { useIngestUrl, useJob, useUploadFile } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const ACCEPT = ".md,.markdown,.txt,.pdf,.docx,.html,.htm";

interface TrackedUpload {
  key: string;
  label: string;
  jobId: string | null;
  noteId: string | null;
  error: string | null;
}

function JobProgress({ upload }: { upload: TrackedUpload }) {
  const job = useJob(upload.jobId);

  if (upload.error) {
    return (
      <div className="flex items-center gap-2 text-sm text-destructive">
        <XCircle className="h-4 w-4 shrink-0" />
        <span className="truncate">{upload.label}</span>
        <span className="truncate text-xs">{upload.error}</span>
      </div>
    );
  }

  const status = job.data?.status ?? "queued";
  const stages = job.data?.stages ?? {};
  const done = status === "completed";
  const failed = status === "failed";

  return (
    <div className="flex items-center gap-2 text-sm">
      {done ? (
        <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
      ) : failed ? (
        <XCircle className="h-4 w-4 shrink-0 text-destructive" />
      ) : (
        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-muted-foreground" />
      )}
      <span className="truncate font-medium">{upload.label}</span>
      <span className="flex gap-1">
        {["extract", "clean", "finalize"].map((stage) => (
          <span
            key={stage}
            className={cn(
              "rounded px-1.5 py-0.5 text-[10px] uppercase tracking-wide",
              stages[stage] === "done"
                ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                : "bg-muted text-muted-foreground"
            )}
          >
            {stage}
          </span>
        ))}
      </span>
      <span className="ml-auto">
        {done && upload.noteId && (
          <Link href={`/notes/${upload.noteId}`} className="text-xs text-primary hover:underline">
            Open note →
          </Link>
        )}
        {failed && (
          <span className="text-xs text-destructive">{job.data?.error ?? "failed"}</span>
        )}
      </span>
    </div>
  );
}

export default function ImportPage() {
  const uploadFile = useUploadFile();
  const ingestUrl = useIngestUrl();
  const [uploads, setUploads] = useState<TrackedUpload[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [url, setUrl] = useState("");

  const handleFiles = useCallback(
    (files: FileList | File[]) => {
      for (const file of Array.from(files)) {
        const key = `${file.name}-${Date.now()}-${Math.random()}`;
        setUploads((prev) => [
          { key, label: file.name, jobId: null, noteId: null, error: null },
          ...prev,
        ]);
        uploadFile.mutate(file, {
          onSuccess: (accepted) =>
            setUploads((prev) =>
              prev.map((u) =>
                u.key === key
                  ? { ...u, jobId: accepted.job_id, noteId: accepted.note_id }
                  : u
              )
            ),
          onError: (error) =>
            setUploads((prev) =>
              prev.map((u) =>
                u.key === key
                  ? {
                      ...u,
                      error:
                        error instanceof ApiError
                          ? error.detail || error.title
                          : "Upload failed",
                    }
                  : u
              )
            ),
        });
      }
    },
    [uploadFile]
  );

  function onIngestUrl() {
    const trimmed = url.trim();
    if (!trimmed) return;
    ingestUrl.mutate(trimmed, {
      onSuccess: (accepted) => {
        setUrl("");
        toast.success("URL queued for ingestion");
        setUploads((prev) => [
          {
            key: `url-${Date.now()}`,
            label: trimmed,
            jobId: accepted.job_id,
            noteId: accepted.note_id,
            error: null,
          },
          ...prev,
        ]);
      },
    });
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Import</h1>
        <p className="text-sm text-muted-foreground">
          Bring documents and web pages into your second brain.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileUp className="h-4 w-4" /> Upload files
          </CardTitle>
          <CardDescription>Markdown, text, PDF, DOCX, or HTML — up to 100MB.</CardDescription>
        </CardHeader>
        <CardContent>
          <label
            className={cn(
              "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed py-12 transition-colors",
              dragOver ? "border-primary bg-accent" : "border-border hover:bg-muted/50"
            )}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              handleFiles(e.dataTransfer.files);
            }}
          >
            <FileUp className="h-8 w-8 text-muted-foreground" />
            <span className="text-sm font-medium">
              Drop files here or click to browse
            </span>
            <span className="text-xs text-muted-foreground">{ACCEPT}</span>
            <input
              type="file"
              multiple
              accept={ACCEPT}
              className="hidden"
              onChange={(e) => {
                if (e.target.files) handleFiles(e.target.files);
                e.target.value = "";
              }}
            />
          </label>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Globe className="h-4 w-4" /> Clip a web page
          </CardTitle>
          <CardDescription>
            The readable article content is extracted and saved as a note.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex gap-2">
          <Input
            placeholder="https://example.com/article"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && onIngestUrl()}
          />
          <Button onClick={onIngestUrl} disabled={ingestUrl.isPending}>
            {ingestUrl.isPending ? "Queuing…" : "Import"}
          </Button>
        </CardContent>
      </Card>

      {uploads.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Progress</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {uploads.map((upload) => (
              <JobProgress key={upload.key} upload={upload} />
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
