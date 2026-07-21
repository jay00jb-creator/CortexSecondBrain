export interface UserOut {
  id: string;
  email: string;
  display_name: string;
}

export interface WorkspaceOut {
  id: string;
  name: string;
  slug: string;
}

export interface MembershipOut {
  workspace: WorkspaceOut;
  role: "owner" | "admin" | "editor" | "viewer";
}

export interface MeOut {
  user: UserOut;
  memberships: MembershipOut[];
}

export interface TokenOut {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface RegisterOut {
  user: UserOut;
  workspace: WorkspaceOut;
}

export interface Tag {
  id: string;
  name: string;
  color: string | null;
  note_count?: number;
}

export type NoteStatus = "pending" | "processing" | "ready" | "failed";

export interface NoteSummary {
  id: string;
  title: string;
  source_type: string;
  status: NoteStatus;
  importance: number;
  is_draft: boolean;
  created_at: string;
  updated_at: string;
  tags: Tag[];
}

export interface Attachment {
  id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
}

export interface Note extends NoteSummary {
  content_md: string;
  source_url: string | null;
  metadata: Record<string, unknown>;
  attachments: Attachment[];
}

export interface NoteList {
  items: NoteSummary[];
  next_cursor: string | null;
}

export interface NoteVersion {
  version: number;
  title: string;
  created_at: string;
}

export interface Collection {
  id: string;
  name: string;
  description: string | null;
  icon: string | null;
  note_count?: number;
}

export interface IngestAccepted {
  note_id: string;
  job_id: string;
}

export type JobStatus = "queued" | "running" | "completed" | "failed";

export interface IngestionJob {
  id: string;
  note_id: string | null;
  status: JobStatus;
  stages: Record<string, string>;
  error: string | null;
  attempts: number;
}

export interface NoteFilters {
  q?: string;
  tag_id?: string;
  collection_id?: string;
  source_type?: string;
  status?: string;
  drafts?: string;
}

// --- Phase 2: enrichment, search, chat ---

export interface Enrichment {
  status: "pending" | "running" | "done" | "failed";
  error: string | null;
  summary: string | null;
  keywords: string[] | null;
  topics: string[] | null;
  category: string | null;
  language: string | null;
  questions: string[] | null;
  action_items: { text: string; due_date: string | null }[] | null;
  detected_dates: { date: string; context: string }[] | null;
  entities: { type: string; name: string }[] | null;
  model_used: string | null;
  enriched_at: string | null;
}

export interface SearchHit {
  note_id: string;
  chunk_id: string | null;
  title: string;
  source_type: string;
  importance: number;
  updated_at: string;
  snippet: string;
  heading_path: string | null;
  score: number;
  matched_by: ("vector" | "keyword")[];
}

export interface SearchOut {
  query: string;
  mode_used: string;
  items: SearchHit[];
}

export interface Citation {
  marker: number;
  note_id: string;
  chunk_id: string | null;
  note_title: string | null;
  snippet: string | null;
}

export interface ChatMessageOut {
  id: string;
  role: "user" | "assistant";
  content: string;
  model: string | null;
  latency_ms: number | null;
  created_at: string;
  citations: Citation[];
}

export interface Conversation {
  id: string;
  title: string | null;
  agent: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessageOut[];
}

// --- Phase 4: AI settings + Agent Studio ---

export interface AISettings {
  ollama_base_url: string;
  model_chat: string;
  model_enrichment: string;
  model_fast: string;
  model_agent: string;
  embedding_model: string;
  embedding_dim: number;
  anthropic_key_set: boolean;
  openrouter_key_set: boolean;
  openai_key_set: boolean;
  voyage_key_set: boolean;
  switched_to: string | null;
  warning: string | null;
}

export interface OllamaModel {
  name: string;
  size_gb: number | null;
  family: string | null;
}

export interface AIModels {
  ollama_reachable: boolean;
  ollama_error: string | null;
  ollama_models: OllamaModel[];
  anthropic_models: string[];
  openrouter_models: string[];
  openai_models: string[];
}

export interface AITestResult {
  ok: boolean;
  latency_ms: number | null;
  detail: string;
  dimensions: number | null;
}

export interface AgentTask {
  name: string;
  instructions: string;
}

export interface Agent {
  id: string;
  name: string;
  icon: string | null;
  description: string | null;
  role: string;
  goal: string;
  backstory: string | null;
  instructions: string | null;
  tools: string[];
  scope: { tag_id?: string; collection_id?: string };
  output_type: "answer" | "draft";
  tasks: AgentTask[];
  is_template: boolean;
  created_at: string;
  updated_at: string;
}

export interface ToolInfo {
  label: string;
  description: string;
}

export interface AgentList {
  items: Agent[];
  tool_catalog: Record<string, ToolInfo>;
}

export interface AgentPayload {
  name: string;
  icon?: string;
  description?: string;
  role: string;
  goal: string;
  backstory?: string;
  instructions?: string;
  tools: string[];
  scope: { tag_id?: string; collection_id?: string };
  output_type: "answer" | "draft";
  tasks: AgentTask[];
}
