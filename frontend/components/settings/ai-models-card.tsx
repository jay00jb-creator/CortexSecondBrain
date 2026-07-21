"use client";

import { CheckCircle2, Loader2, RefreshCw, X, XCircle, Zap } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAIModels, useAISettings, useTestAI, useUpdateAISettings } from "@/lib/hooks";

function ModelInput({
  label,
  value,
  onChange,
  suggestions,
  hint,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  suggestions: string[];
  hint?: string;
  disabled?: boolean;
}) {
  const listId = useId();
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      <Input
        list={listId}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        spellCheck={false}
      />
      <datalist id={listId}>
        {suggestions.map((suggestion) => (
          <option key={suggestion} value={suggestion} />
        ))}
      </datalist>
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

interface ProviderRowProps {
  name: string;
  placeholder: string;
  keySet: boolean;
  value: string;
  onChange: (value: string) => void;
  onRemove: () => void;
  disabled: boolean;
}

function ProviderKeyRow({
  name, placeholder, keySet, value, onChange, onRemove, disabled,
}: ProviderRowProps) {
  return (
    <div className="space-y-1.5">
      <Label className="flex items-center gap-2">
        {name} API key {keySet && <Badge variant="success">active</Badge>}
      </Label>
      <div className="flex gap-2">
        <Input
          type="password"
          placeholder={keySet ? "•••••••• (saved — leave blank to keep)" : placeholder}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled}
          autoComplete="off"
        />
        {keySet && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onRemove}
            disabled={disabled}
            aria-label={`Remove ${name} key`}
            title="Remove key (switches back to Ollama)"
          >
            <X className="text-destructive" />
          </Button>
        )}
      </div>
    </div>
  );
}

export function AIModelsCard({ isAdmin }: { isAdmin: boolean }) {
  const settings = useAISettings();
  const update = useUpdateAISettings();
  const testAI = useTestAI();

  const [form, setForm] = useState<Record<string, string>>({});
  const [keys, setKeys] = useState({ anthropic: "", openrouter: "", openai: "" });
  const [testResult, setTestResult] = useState<string | null>(null);

  useEffect(() => {
    if (settings.data) {
      setForm({
        ollama_base_url: settings.data.ollama_base_url,
        model_chat: settings.data.model_chat,
        model_enrichment: settings.data.model_enrichment,
        model_fast: settings.data.model_fast,
        model_agent: settings.data.model_agent,
        embedding_model: settings.data.embedding_model,
      });
    }
  }, [settings.data]);

  const models = useAIModels(form.ollama_base_url);
  const suggestions = [
    ...(models.data?.ollama_models.map((m) => `ollama:${m.name}`) ?? []),
    ...(models.data?.anthropic_models.map((m) => `anthropic:${m}`) ?? []),
    ...(models.data?.openrouter_models.map((m) => `openrouter:${m}`) ?? []),
    ...(models.data?.openai_models.map((m) => `openai:${m}`) ?? []),
  ];
  const activeProvider = form.model_chat?.split(":")[0] ?? "ollama";
  const embeddingChanged =
    settings.data && form.embedding_model !== settings.data.embedding_model;

  function set(key: string, value: string) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function onSave() {
    const anthropic = keys.anthropic.trim();
    const openrouter = keys.openrouter.trim();
    const openai = keys.openai.trim();
    update.mutate(
      {
        ...form,
        ...(anthropic ? { anthropic_api_key: anthropic } : {}),
        ...(openrouter ? { openrouter_api_key: openrouter } : {}),
        ...(openai ? { openai_api_key: openai } : {}),
      } as Parameters<typeof update.mutate>[0],
      { onSuccess: () => setKeys({ anthropic: "", openrouter: "", openai: "" }) }
    );
  }

  function onRemoveKey(provider: "anthropic" | "openrouter" | "openai") {
    update.mutate({ [`${provider}_api_key`]: "" } as Parameters<typeof update.mutate>[0]);
  }

  async function onTest(kind: "chat" | "embedding") {
    setTestResult("testing…");
    const model = kind === "chat" ? form.model_chat : form.embedding_model;
    testAI.mutate(
      { kind, model },
      {
        onSuccess: (result) =>
          setTestResult(
            `${result.ok ? "✓" : "✗"} ${result.detail}` +
              (result.latency_ms != null ? ` (${(result.latency_ms / 1000).toFixed(1)}s)` : "")
          ),
        onError: () => setTestResult("✗ test failed"),
      }
    );
  }

  if (settings.isLoading || !form.model_chat) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>AI Models</CardTitle>
        </CardHeader>
        <CardContent>
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Zap className="h-4 w-4" /> AI Models
          <Badge variant={activeProvider === "ollama" ? "secondary" : "default"}>
            using {activeProvider}
          </Badge>
        </CardTitle>
        <CardDescription>
          Local Ollama by default. Save an external provider key below and all text
          generation switches to it automatically — remove the key to fall back to Ollama.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {/* --- External providers --- */}
        <div className="space-y-3 rounded-lg border border-border p-4">
          <div className="text-sm font-semibold">External providers</div>
          <ProviderKeyRow
            name="OpenRouter" placeholder="sk-or-v1-…"
            keySet={!!settings.data?.openrouter_key_set}
            value={keys.openrouter}
            onChange={(v) => setKeys((k) => ({ ...k, openrouter: v }))}
            onRemove={() => onRemoveKey("openrouter")}
            disabled={!isAdmin}
          />
          <ProviderKeyRow
            name="Anthropic" placeholder="sk-ant-…"
            keySet={!!settings.data?.anthropic_key_set}
            value={keys.anthropic}
            onChange={(v) => setKeys((k) => ({ ...k, anthropic: v }))}
            onRemove={() => onRemoveKey("anthropic")}
            disabled={!isAdmin}
          />
          <ProviderKeyRow
            name="OpenAI" placeholder="sk-…"
            keySet={!!settings.data?.openai_key_set}
            value={keys.openai}
            onChange={(v) => setKeys((k) => ({ ...k, openai: v }))}
            onRemove={() => onRemoveKey("openai")}
            disabled={!isAdmin}
          />
          <p className="text-xs text-muted-foreground">
            Saving a new key sets every model below to that provider. You can still
            fine-tune individual models afterwards — type any model id the provider offers.
          </p>
        </div>

        {/* --- Ollama endpoint --- */}
        <div className="space-y-1.5">
          <Label>Ollama endpoint (local fallback + embeddings)</Label>
          <div className="flex gap-2">
            <Input
              value={form.ollama_base_url ?? ""}
              onChange={(e) => set("ollama_base_url", e.target.value)}
              disabled={!isAdmin}
              placeholder="http://host.docker.internal:11434"
            />
            <Button variant="secondary" size="icon" onClick={() => models.refetch()}
              aria-label="Refresh models">
              <RefreshCw className={models.isFetching ? "animate-spin" : ""} />
            </Button>
          </div>
          <div className="flex items-center gap-2 text-xs">
            {models.data?.ollama_reachable ? (
              <>
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                <span className="text-muted-foreground">
                  Connected — {models.data.ollama_models.length} models installed
                </span>
              </>
            ) : models.data ? (
              <>
                <XCircle className="h-3.5 w-3.5 text-destructive" />
                <span className="text-destructive">Not reachable</span>
              </>
            ) : null}
          </div>
        </div>

        {/* --- Model roles --- */}
        <div className="grid gap-4 sm:grid-cols-2">
          <ModelInput label="Chat model" value={form.model_chat}
            onChange={(v) => set("model_chat", v)} suggestions={suggestions}
            disabled={!isAdmin} />
          <ModelInput label="Agent model" value={form.model_agent}
            onChange={(v) => set("model_agent", v)} suggestions={suggestions}
            disabled={!isAdmin} />
          <ModelInput label="Enrichment model" value={form.model_enrichment}
            onChange={(v) => set("model_enrichment", v)} suggestions={suggestions}
            hint="Summaries, keywords, entities — runs on every note" disabled={!isAdmin} />
          <ModelInput label="Fast model" value={form.model_fast}
            onChange={(v) => set("model_fast", v)} suggestions={suggestions}
            hint="Query planning and quick internal calls" disabled={!isAdmin} />
        </div>

        <ModelInput
          label={`Embedding model (${settings.data?.embedding_dim}-dim index — always local)`}
          value={form.embedding_model}
          onChange={(v) => set("embedding_model", v)}
          suggestions={models.data?.ollama_models.map((m) => `ollama:${m.name}`) ?? []}
          hint="Embeddings stay on Ollama regardless of the chat provider. Changing the model re-indexes every note."
          disabled={!isAdmin}
        />
        {embeddingChanged && (
          <Badge variant="warning">
            Embedding model changed — saving will re-embed the whole workspace
          </Badge>
        )}

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <Button onClick={onSave} disabled={!isAdmin || update.isPending}>
            {update.isPending ? "Saving…" : "Save"}
          </Button>
          <Button variant="secondary" onClick={() => onTest("chat")} disabled={testAI.isPending}>
            Test chat model
          </Button>
          <Button variant="secondary" onClick={() => onTest("embedding")} disabled={testAI.isPending}>
            Test embeddings
          </Button>
          {testResult && <span className="text-xs text-muted-foreground">{testResult}</span>}
        </div>
        {!isAdmin && (
          <p className="text-xs text-muted-foreground">
            Only workspace admins can change AI settings.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
