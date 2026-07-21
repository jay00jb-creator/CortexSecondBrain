"use client";

import { Loader2, MessageSquarePlus, Send, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { Citation } from "@/lib/api/types";
import { streamChatMessage } from "@/lib/chat-stream";
import {
  useAgents,
  useConversation,
  useConversations,
  useCreateConversation,
  useDeleteConversation,
} from "@/lib/hooks";
import { cn } from "@/lib/utils";

interface LiveMessage {
  role: "user" | "assistant";
  content: string;
  citations: { marker: number; note_id: string; title: string }[];
  activity?: { kind: string; label: string }[];
  draft?: { note_id: string; title: string };
  streaming?: boolean;
}

function CitationChips({
  citations,
}: {
  citations: { marker: number; note_id: string; title: string | null }[];
}) {
  if (!citations.length) return null;
  return (
    <div className="mt-2 flex flex-wrap gap-1.5">
      {citations.map((c) => (
        <Link key={c.marker} href={`/notes/${c.note_id}`}>
          <Badge variant="outline" className="hover:border-primary hover:text-primary">
            [{c.marker}] {c.title ?? "note"}
          </Badge>
        </Link>
      ))}
    </div>
  );
}

function MessageBubble({ message }: { message: LiveMessage }) {
  return (
    <div className={cn("flex", message.role === "user" ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
          message.role === "user"
            ? "bg-primary text-primary-foreground"
            : "border border-border bg-card"
        )}
      >
        {!!message.activity?.length && (
          <div className="mb-2 space-y-0.5 border-b border-border pb-2">
            {message.activity.slice(-6).map((a, i) => (
              <div key={i} className="truncate text-xs text-muted-foreground">
                🔧 {a.label}
              </div>
            ))}
          </div>
        )}
        <div className="whitespace-pre-wrap">
          {message.content}
          {message.streaming && (
            <Loader2 className="ml-1 inline h-3.5 w-3.5 animate-spin text-muted-foreground" />
          )}
        </div>
        {message.draft && (
          <Link
            href={`/notes/${message.draft.note_id}`}
            className="mt-2 block rounded-lg border border-primary/40 bg-accent px-3 py-2 text-xs font-medium text-accent-foreground hover:border-primary"
          >
            📝 Draft created: {message.draft.title} — review &amp; publish
          </Link>
        )}
        {message.role === "assistant" && <CitationChips citations={message.citations} />}
      </div>
    </div>
  );
}

export default function ChatPage() {
  const queryClient = useQueryClient();
  const conversations = useConversations();
  const createConversation = useCreateConversation();
  const deleteConversation = useDeleteConversation();

  const agents = useAgents();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [agentId, setAgentId] = useState("");
  const conversation = useConversation(selectedId);
  const [live, setLive] = useState<LiveMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Historical messages from the server + any live streaming ones
  const history: LiveMessage[] =
    conversation.data?.messages.map((m) => ({
      role: m.role,
      content: m.content,
      citations: m.citations.map((c: Citation) => ({
        marker: c.marker,
        note_id: c.note_id,
        title: c.note_title ?? "note",
      })),
    })) ?? [];
  const messages = [...history, ...live];

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, live]);

  async function ensureConversation(): Promise<string> {
    if (selectedId) return selectedId;
    const created = await createConversation.mutateAsync(agentId || undefined);
    setSelectedId(created.id);
    return created.id;
  }

  async function send() {
    const content = input.trim();
    if (!content || busy) return;
    setInput("");
    setBusy(true);
    const conversationId = await ensureConversation();

    setLive([
      { role: "user", content, citations: [] },
      { role: "assistant", content: "", citations: [], streaming: true },
    ]);

    await streamChatMessage(conversationId, content, {
      onDelta: (text) =>
        setLive((prev) => {
          const next = [...prev];
          next[1] = { ...next[1], content: next[1].content + text };
          return next;
        }),
      onCitation: (citation) =>
        setLive((prev) => {
          const next = [...prev];
          next[1] = { ...next[1], citations: [...next[1].citations, citation] };
          return next;
        }),
      onActivity: (activity) =>
        setLive((prev) => {
          const next = [...prev];
          next[1] = { ...next[1], activity: [...(next[1].activity ?? []), activity] };
          return next;
        }),
      onDraftCreated: (draft) =>
        setLive((prev) => {
          const next = [...prev];
          next[1] = { ...next[1], draft };
          return next;
        }),
      onEnd: () => {
        setBusy(false);
        setLive([]);
        queryClient.invalidateQueries({ queryKey: ["conversation", conversationId] });
        queryClient.invalidateQueries({ queryKey: ["conversations"] });
      },
      onError: (detail) => {
        setBusy(false);
        setLive((prev) => {
          const next = [...prev];
          next[1] = {
            ...next[1],
            streaming: false,
            content: next[1].content || `⚠ ${detail}`,
          };
          return next;
        });
      },
    });
    setBusy(false);
  }

  return (
    <div className="flex h-[calc(100vh-8.5rem)] gap-4">
      {/* Conversation list */}
      <aside className="hidden w-60 shrink-0 flex-col md:flex">
        <Button
          size="sm"
          className="mb-2 w-full"
          onClick={() => {
            setSelectedId(null);
            setLive([]);
          }}
        >
          <MessageSquarePlus /> New chat
        </Button>
        {!selectedId && (
          <select
            className="mb-3 h-8 w-full rounded-md border border-input bg-card px-2 text-xs focus-visible:outline-none"
            value={agentId}
            onChange={(e) => setAgentId(e.target.value)}
            aria-label="Choose assistant"
          >
            <option value="">💬 Ask my notes (default)</option>
            {agents.data?.items.map((agent) => (
              <option key={agent.id} value={agent.id}>
                {agent.icon} {agent.name}
              </option>
            ))}
          </select>
        )}
        <div className="flex-1 space-y-0.5 overflow-y-auto">
          {conversations.data?.items.map((c) => (
            <div key={c.id} className="group flex items-center">
              <button
                onClick={() => {
                  setSelectedId(c.id);
                  setLive([]);
                }}
                className={cn(
                  "flex-1 truncate rounded-md px-3 py-2 text-left text-sm transition-colors",
                  selectedId === c.id
                    ? "bg-accent text-accent-foreground"
                    : "text-muted-foreground hover:bg-muted"
                )}
              >
                {c.title ?? "Untitled chat"}
              </button>
              <button
                className="p-1 opacity-0 transition-opacity group-hover:opacity-100"
                onClick={() =>
                  deleteConversation.mutate(c.id, {
                    onSuccess: () => selectedId === c.id && setSelectedId(null),
                  })
                }
                aria-label="Delete conversation"
              >
                <Trash2 className="h-3.5 w-3.5 text-destructive" />
              </button>
            </div>
          ))}
        </div>
      </aside>

      {/* Thread */}
      <div className="flex min-w-0 flex-1 flex-col rounded-xl border border-border bg-background">
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="text-lg font-semibold">Chat with your second brain</div>
              <p className="mt-1 max-w-sm text-sm text-muted-foreground">
                Answers come only from your own notes, with citations. Powered by your
                local model — the first reply after a quiet period can take a little longer.
              </p>
            </div>
          ) : (
            messages.map((message, index) => <MessageBubble key={index} message={message} />)
          )}
          <div ref={bottomRef} />
        </div>
        <div className="flex items-end gap-2 border-t border-border p-3">
          <Textarea
            placeholder="Ask your notes anything…"
            rows={1}
            className="max-h-32 flex-1 resize-none"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
          />
          <Button size="icon" onClick={send} disabled={busy || !input.trim()} aria-label="Send">
            {busy ? <Loader2 className="animate-spin" /> : <Send />}
          </Button>
        </div>
      </div>
    </div>
  );
}
