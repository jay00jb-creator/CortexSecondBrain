import Cookies from "js-cookie";

import { TOKEN_COOKIE } from "@/lib/api/client";
import { useWorkspaceStore } from "@/lib/stores/workspace";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export interface StreamHandlers {
  onDelta: (text: string) => void;
  onCitation: (citation: { marker: number; note_id: string; title: string }) => void;
  onEnd: () => void;
  onError: (detail: string) => void;
  // Agent-run events (optional — plain RAG chat never emits these)
  onActivity?: (activity: { kind: string; label: string }) => void;
  onDraftCreated?: (draft: { note_id: string; title: string }) => void;
}

/** POST a chat message and consume the SSE reply (EventSource can't POST). */
export async function streamChatMessage(
  conversationId: string,
  content: string,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  return streamSse(
    `${BASE_URL}/conversations/${conversationId}/messages`,
    { content },
    handlers,
    signal
  );
}

/** Run an agent directly (outside a conversation) and consume its SSE stream. */
export async function streamAgentRun(
  agentId: string,
  input: string,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  return streamSse(`${BASE_URL}/agents/${agentId}/run`, { input }, handlers, signal);
}

async function streamSse(
  url: string,
  body: unknown,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const token = Cookies.get(TOKEN_COOKIE);
  const workspaceId = useWorkspaceStore.getState().workspaceId;

  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      "X-Workspace-Id": workspaceId ?? "",
    },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body) {
    let detail = `Request failed (${response.status})`;
    try {
      detail = (await response.json()).detail ?? detail;
    } catch {}
    handlers.onError(detail);
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let currentEvent = "";

  const processLine = (line: string) => {
    if (line.startsWith("event:")) {
      currentEvent = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      const raw = line.slice(5).trim();
      if (!raw) return;
      try {
        const data = JSON.parse(raw);
        if (currentEvent === "delta") handlers.onDelta(data.text);
        else if (currentEvent === "citation") handlers.onCitation(data);
        else if (currentEvent === "message_end" || currentEvent === "run_end") handlers.onEnd();
        else if (currentEvent === "error") handlers.onError(data.detail ?? "stream error");
        else if (currentEvent === "tool_call")
          handlers.onActivity?.({ kind: "tool", label: `${data.tool}: ${data.detail ?? ""}` });
        else if (currentEvent === "tool_result")
          handlers.onActivity?.({ kind: "result", label: `${data.tool} → ${data.summary ?? "done"}` });
        else if (currentEvent === "task_start")
          handlers.onActivity?.({ kind: "task", label: `task: ${data.name}` });
        else if (currentEvent === "task_done")
          handlers.onActivity?.({ kind: "result", label: `finished: ${data.name}` });
        else if (currentEvent === "draft_created")
          handlers.onDraftCreated?.(data);
      } catch {
        // ignore malformed keepalive/partial lines
      }
    }
  };

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) processLine(line);
  }
}
