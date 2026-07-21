"use client";

import { ExternalLink, Loader2, Play, Wrench } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import type { Agent } from "@/lib/api/types";
import { streamAgentRun } from "@/lib/chat-stream";

interface Activity {
  kind: string;
  label: string;
}

export function AgentRunDialog({
  agent,
  onClose,
}: {
  agent: Agent | null;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [running, setRunning] = useState(false);
  const [activity, setActivity] = useState<Activity[]>([]);
  const [output, setOutput] = useState("");
  const [draft, setDraft] = useState<{ note_id: string; title: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  function reset() {
    setActivity([]);
    setOutput("");
    setDraft(null);
    setError(null);
  }

  async function run() {
    if (!agent || !input.trim() || running) return;
    reset();
    setRunning(true);
    await streamAgentRun(agent.id, input.trim(), {
      onActivity: (a) => setActivity((prev) => [...prev.slice(-30), a]),
      onDelta: (text) => setOutput((prev) => prev + text),
      onCitation: () => {},
      onDraftCreated: (d) => {
        setDraft(d);
        queryClient.invalidateQueries({ queryKey: ["notes"] });
      },
      onEnd: () => setRunning(false),
      onError: (detail) => {
        setError(detail);
        setRunning(false);
      },
    });
    setRunning(false);
  }

  return (
    <Dialog open={!!agent} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            {agent?.icon} Run {agent?.name}
          </DialogTitle>
          <DialogDescription>{agent?.goal}</DialogDescription>
        </DialogHeader>

        <div className="space-y-3">
          <Textarea
            placeholder="What should the agent work on?"
            rows={3}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={running}
          />
          <Button onClick={run} disabled={running || !input.trim()} className="w-full">
            {running ? <Loader2 className="animate-spin" /> : <Play />}
            {running ? "Working… (local model, this can take a few minutes)" : "Run agent"}
          </Button>

          {activity.length > 0 && (
            <div className="max-h-32 space-y-1 overflow-y-auto rounded-lg border border-border bg-muted/40 p-2.5">
              {activity.map((a, i) => (
                <div key={i} className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Wrench className="h-3 w-3 shrink-0" />
                  <span className="truncate">{a.label}</span>
                </div>
              ))}
              {running && (
                <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Loader2 className="h-3 w-3 animate-spin" /> …
                </div>
              )}
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {error}
            </div>
          )}

          {output && (
            <div className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-lg border border-border bg-card p-3 text-sm leading-relaxed">
              {output}
            </div>
          )}

          {draft && (
            <Link
              href={`/notes/${draft.note_id}`}
              className="flex items-center gap-2 rounded-lg border border-primary/40 bg-accent px-3 py-2.5 text-sm font-medium text-accent-foreground hover:border-primary"
            >
              <ExternalLink className="h-4 w-4" />
              Draft created: {draft.title} — review &amp; publish
            </Link>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
