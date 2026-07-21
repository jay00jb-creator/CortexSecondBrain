"use client";

import { Plus, X } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { Agent, AgentPayload, AgentTask, ToolInfo } from "@/lib/api/types";
import { useCollections, useCreateAgent, useTags, useUpdateAgent } from "@/lib/hooks";

const selectClass =
  "h-9 w-full rounded-md border border-input bg-card px-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

const EMPTY: AgentPayload = {
  name: "",
  icon: "🤖",
  description: "",
  role: "",
  goal: "",
  backstory: "",
  instructions: "",
  tools: ["search_notes", "read_note"],
  scope: {},
  output_type: "answer",
  tasks: [],
};

export function AgentEditor({
  open,
  onClose,
  agent,
  toolCatalog,
}: {
  open: boolean;
  onClose: () => void;
  agent: Agent | null; // null = create new
  toolCatalog: Record<string, ToolInfo>;
}) {
  const create = useCreateAgent();
  const update = useUpdateAgent();
  const tags = useTags();
  const collections = useCollections();
  const [form, setForm] = useState<AgentPayload>(EMPTY);

  useEffect(() => {
    if (agent) {
      setForm({
        name: agent.name,
        icon: agent.icon ?? "🤖",
        description: agent.description ?? "",
        role: agent.role,
        goal: agent.goal,
        backstory: agent.backstory ?? "",
        instructions: agent.instructions ?? "",
        tools: agent.tools,
        scope: agent.scope ?? {},
        output_type: agent.output_type,
        tasks: agent.tasks ?? [],
      });
    } else {
      setForm(EMPTY);
    }
  }, [agent, open]);

  function set<K extends keyof AgentPayload>(key: K, value: AgentPayload[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function toggleTool(tool: string) {
    set(
      "tools",
      form.tools.includes(tool)
        ? form.tools.filter((t) => t !== tool)
        : [...form.tools, tool]
    );
  }

  function setTask(index: number, patch: Partial<AgentTask>) {
    set(
      "tasks",
      form.tasks.map((task, i) => (i === index ? { ...task, ...patch } : task))
    );
  }

  function onSave() {
    const payload = { ...form };
    if (!payload.name.trim() || !payload.role.trim() || !payload.goal.trim()) return;
    if (agent) {
      update.mutate({ id: agent.id, ...payload }, { onSuccess: onClose });
    } else {
      create.mutate(payload, { onSuccess: onClose });
    }
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{agent ? `Edit ${agent.name}` : "New agent"}</DialogTitle>
          <DialogDescription>
            Define who the agent is, what it may use, and how it works. No code needed.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="flex gap-3">
            <div className="w-16 space-y-1.5">
              <Label>Icon</Label>
              <Input value={form.icon ?? ""} maxLength={4}
                onChange={(e) => set("icon", e.target.value)} />
            </div>
            <div className="flex-1 space-y-1.5">
              <Label>Name</Label>
              <Input value={form.name} placeholder="e.g. Weekly Report Writer"
                onChange={(e) => set("name", e.target.value)} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Description</Label>
            <Input value={form.description ?? ""} placeholder="What is this agent for?"
              onChange={(e) => set("description", e.target.value)} />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Role</Label>
              <Input value={form.role} placeholder="e.g. Research analyst"
                onChange={(e) => set("role", e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label>Output</Label>
              <select className={selectClass} value={form.output_type}
                onChange={(e) => set("output_type", e.target.value as "answer" | "draft")}>
                <option value="answer">Chat answer</option>
                <option value="draft">Draft note (review &amp; publish)</option>
              </select>
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Goal</Label>
            <Textarea rows={2} value={form.goal}
              placeholder="What should this agent achieve on every run?"
              onChange={(e) => set("goal", e.target.value)} />
          </div>

          <div className="space-y-1.5">
            <Label>Backstory (optional)</Label>
            <Textarea rows={2} value={form.backstory ?? ""}
              placeholder="Personality and working style, e.g. 'You are skeptical and precise…'"
              onChange={(e) => set("backstory", e.target.value)} />
          </div>

          <div className="space-y-1.5">
            <Label>Instructions (optional)</Label>
            <Textarea rows={2} value={form.instructions ?? ""}
              placeholder="Output format rules, sections to include, tone…"
              onChange={(e) => set("instructions", e.target.value)} />
          </div>

          <div className="space-y-1.5">
            <Label>Tools</Label>
            <div className="space-y-2">
              {Object.entries(toolCatalog).map(([tool, info]) => (
                <label key={tool} className="flex cursor-pointer items-start gap-2 text-sm">
                  <input type="checkbox" className="mt-0.5"
                    checked={form.tools.includes(tool)}
                    onChange={() => toggleTool(tool)} />
                  <span>
                    <span className="font-medium">{info.label}</span>
                    <span className="block text-xs text-muted-foreground">{info.description}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Limit knowledge to tag (optional)</Label>
              <select className={selectClass} value={form.scope.tag_id ?? ""}
                onChange={(e) => set("scope", { ...form.scope, tag_id: e.target.value || undefined })}>
                <option value="">All notes</option>
                {tags.data?.items.map((tag) => (
                  <option key={tag.id} value={tag.id}>{tag.name}</option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <Label>Limit to collection (optional)</Label>
              <select className={selectClass} value={form.scope.collection_id ?? ""}
                onChange={(e) =>
                  set("scope", { ...form.scope, collection_id: e.target.value || undefined })}>
                <option value="">All notes</option>
                {collections.data?.items.map((collection) => (
                  <option key={collection.id} value={collection.id}>{collection.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label>Task pipeline (optional, runs in order)</Label>
              <Button variant="ghost" size="sm" disabled={form.tasks.length >= 5}
                onClick={() => set("tasks", [...form.tasks, { name: "", instructions: "" }])}>
                <Plus className="h-3.5 w-3.5" /> Add task
              </Button>
            </div>
            {form.tasks.length === 0 && (
              <p className="text-xs text-muted-foreground">
                No tasks: the agent answers in a single pass. Add tasks for multi-step work
                like outline → draft.
              </p>
            )}
            {form.tasks.map((task, index) => (
              <div key={index} className="space-y-1.5 rounded-lg border border-border p-3">
                <div className="flex items-center gap-2">
                  <Input className="h-8" placeholder={`Task ${index + 1} name`}
                    value={task.name}
                    onChange={(e) => setTask(index, { name: e.target.value })} />
                  <Button variant="ghost" size="icon" aria-label="Remove task"
                    onClick={() => set("tasks", form.tasks.filter((_, i) => i !== index))}>
                    <X className="h-4 w-4" />
                  </Button>
                </div>
                <Textarea rows={2} placeholder="What should this step produce?"
                  value={task.instructions}
                  onChange={(e) => setTask(index, { instructions: e.target.value })} />
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <Button variant="secondary" onClick={onClose}>Cancel</Button>
            <Button onClick={onSave} disabled={create.isPending || update.isPending}>
              {agent ? "Save changes" : "Create agent"}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
