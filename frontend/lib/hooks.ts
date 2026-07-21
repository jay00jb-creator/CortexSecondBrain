"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { toast } from "sonner";

import { api, ApiError } from "@/lib/api/client";
import type {
  Agent,
  AgentList,
  AgentPayload,
  AIModels,
  AISettings,
  AITestResult,
  Collection,
  Conversation,
  ConversationDetail,
  Enrichment,
  IngestAccepted,
  IngestionJob,
  MeOut,
  Note,
  NoteFilters,
  NoteList,
  NoteVersion,
  SearchOut,
  Tag,
} from "@/lib/api/types";

export function onApiError(error: unknown) {
  if (error instanceof ApiError) toast.error(error.title, { description: error.detail });
  else toast.error("Something went wrong");
}

// --- Me ---

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: () => api<MeOut>("/me", { workspace: false }),
  });
}

// --- Notes ---

export function useNotes(filters: NoteFilters, limit = 20) {
  return useInfiniteQuery({
    queryKey: ["notes", filters, limit],
    queryFn: ({ pageParam }) =>
      api<NoteList>("/notes", {
        params: { ...filters, cursor: pageParam || undefined, limit },
      }),
    initialPageParam: "",
    getNextPageParam: (lastPage) => lastPage.next_cursor,
  });
}

export function useNote(id: string, poll = false) {
  return useQuery({
    queryKey: ["note", id],
    queryFn: () => api<Note>(`/notes/${id}`),
    refetchInterval: poll ? 1500 : false,
  });
}

export function useNoteVersions(id: string) {
  return useQuery({
    queryKey: ["note-versions", id],
    queryFn: () => api<{ items: NoteVersion[] }>(`/notes/${id}/versions`),
  });
}

export function useCreateNote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      title: string;
      content_md: string;
      importance?: number;
      tag_ids?: string[];
    }) => api<Note>("/notes", { method: "POST", body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notes"] }),
    onError: onApiError,
  });
}

export function useUpdateNote(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      title?: string;
      content_md?: string;
      importance?: number;
      tag_ids?: string[];
    }) => api<Note>(`/notes/${id}`, { method: "PATCH", body }),
    onSuccess: (note) => {
      queryClient.setQueryData(["note", id], note);
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["note-versions", id] });
    },
    onError: onApiError,
  });
}

export function useDeleteNote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/notes/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      toast.success("Note deleted");
    },
    onError: onApiError,
  });
}

export interface BulkNotesPayload {
  note_ids: string[];
  action:
    | "delete"
    | "publish"
    | "add_tag"
    | "remove_tag"
    | "add_to_collection"
    | "remove_from_collection"
    | "set_importance";
  tag_id?: string;
  collection_id?: string;
  importance?: number;
}

export function useBulkNotes() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: BulkNotesPayload) =>
      api<{ affected: number }>("/notes/bulk", { method: "POST", body }),
    onSuccess: (result, variables) => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      const labels: Record<string, string> = {
        delete: "deleted",
        publish: "published",
        add_tag: "tagged",
        remove_tag: "untagged",
        add_to_collection: "added to collection",
        remove_from_collection: "removed from collection",
        set_importance: "updated",
      };
      toast.success(`${result.affected} notes ${labels[variables.action] ?? "updated"}`);
    },
    onError: onApiError,
  });
}

// --- Tags ---

export function useTags() {
  return useQuery({
    queryKey: ["tags"],
    queryFn: () => api<{ items: Tag[] }>("/tags"),
  });
}

export function useCreateTag() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; color?: string }) =>
      api<Tag>("/tags", { method: "POST", body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tags"] }),
    onError: onApiError,
  });
}

export function useUpdateTag() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; name?: string; color?: string }) =>
      api<Tag>(`/tags/${id}`, { method: "PATCH", body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tags"] }),
    onError: onApiError,
  });
}

export function useDeleteTag() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/tags/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      queryClient.invalidateQueries({ queryKey: ["notes"] });
    },
    onError: onApiError,
  });
}

// --- Collections ---

export function useCollections() {
  return useQuery({
    queryKey: ["collections"],
    queryFn: () => api<{ items: Collection[] }>("/collections"),
  });
}

export function useCollection(id: string) {
  return useQuery({
    queryKey: ["collection", id],
    queryFn: () => api<Collection>(`/collections/${id}`),
  });
}

export function useCreateCollection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; description?: string; icon?: string }) =>
      api<Collection>("/collections", { method: "POST", body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["collections"] }),
    onError: onApiError,
  });
}

export function useDeleteCollection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/collections/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["collections"] }),
    onError: onApiError,
  });
}

export function useAddNoteToCollection(collectionId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (noteId: string) =>
      api<void>(`/collections/${collectionId}/notes`, {
        method: "POST",
        body: { note_id: noteId },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
    },
    onError: onApiError,
  });
}

export function useRemoveNoteFromCollection(collectionId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (noteId: string) =>
      api<void>(`/collections/${collectionId}/notes/${noteId}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notes"] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
    },
    onError: onApiError,
  });
}

// --- Ingestion ---

export function useUploadFile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      return api<IngestAccepted>("/ingest/upload", { method: "POST", formData });
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notes"] }),
  });
}

export function useIngestUrl() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (url: string) =>
      api<IngestAccepted>("/ingest/url", { method: "POST", body: { url } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notes"] }),
    onError: onApiError,
  });
}

// --- Enrichment ---

export function useEnrichment(noteId: string, noteReady: boolean) {
  return useQuery({
    queryKey: ["enrichment", noteId],
    queryFn: () => api<Enrichment>(`/notes/${noteId}/enrichment`),
    enabled: noteReady,
    retry: false,
    // Poll while the enrichment pipeline is still working
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status === "done" || status === "failed") return false;
      return 4000;
    },
  });
}

// --- Search ---

export function useSearch(
  query: string,
  mode: "hybrid" | "vector" | "keyword",
  sourceType?: string
) {
  return useQuery({
    queryKey: ["search", query, mode, sourceType],
    queryFn: () =>
      api<SearchOut>("/search", {
        method: "POST",
        body: {
          query,
          mode,
          filters: { source_type: sourceType || undefined },
          limit: 20,
        },
      }),
    enabled: query.trim().length > 0,
    staleTime: 30_000,
  });
}

// --- Chat ---

export function useConversations() {
  return useQuery({
    queryKey: ["conversations"],
    queryFn: () => api<{ items: Conversation[] }>("/conversations"),
  });
}

export function useConversation(id: string | null) {
  return useQuery({
    queryKey: ["conversation", id],
    queryFn: () => api<ConversationDetail>(`/conversations/${id}`),
    enabled: !!id,
  });
}

export function useCreateConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (agentId?: string) =>
      api<Conversation>("/conversations", {
        method: "POST",
        body: agentId ? { agent_id: agentId } : {},
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["conversations"] }),
    onError: onApiError,
  });
}

// --- AI settings ---

export function useAISettings() {
  return useQuery({
    queryKey: ["ai-settings"],
    queryFn: () => api<AISettings>("/ai/settings"),
  });
}

export function useAIModels(baseUrl?: string) {
  return useQuery({
    queryKey: ["ai-models", baseUrl],
    queryFn: () =>
      api<AIModels>("/ai/models", { params: { base_url: baseUrl || undefined } }),
    staleTime: 30_000,
  });
}

export function useUpdateAISettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (
      body: Partial<AISettings> & {
        anthropic_api_key?: string;
        openrouter_api_key?: string;
        openai_api_key?: string;
      }
    ) => api<AISettings>("/ai/settings", { method: "PATCH", body }),
    onSuccess: (settings) => {
      queryClient.invalidateQueries({ queryKey: ["ai-settings"] });
      queryClient.invalidateQueries({ queryKey: ["ai-models"] });
      if (settings.switched_to) {
        toast.success(
          `Key verified ✓ — switched all chat/agent/enrichment models to ${settings.switched_to}. Ollama is no longer used for text generation.`
        );
      } else {
        toast.success("AI settings saved");
      }
      if (settings.warning) {
        toast.warning(settings.warning);
      }
    },
    onError: onApiError,
  });
}

export function useTestAI() {
  return useMutation({
    mutationFn: (body: { kind: "chat" | "embedding"; model?: string }) =>
      api<AITestResult>("/ai/test", { method: "POST", body }),
    onError: onApiError,
  });
}

// --- Agents ---

export function useAgents() {
  return useQuery({
    queryKey: ["agents"],
    queryFn: () => api<AgentList>("/agents"),
  });
}

export function useCreateAgent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: AgentPayload) => api<Agent>("/agents", { method: "POST", body }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agents"] });
      toast.success("Agent created");
    },
    onError: onApiError,
  });
}

export function useUpdateAgent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: Partial<AgentPayload> & { id: string }) =>
      api<Agent>(`/agents/${id}`, { method: "PATCH", body }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agents"] });
      toast.success("Agent saved");
    },
    onError: onApiError,
  });
}

export function useDeleteAgent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/agents/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["agents"] }),
    onError: onApiError,
  });
}

export function useDeleteConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/conversations/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["conversations"] }),
    onError: onApiError,
  });
}

export function useJob(jobId: string | null) {
  return useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api<IngestionJob>(`/jobs/${jobId}`),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "completed" || status === "failed" ? false : 1500;
    },
  });
}
