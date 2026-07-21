"use client";

import { Bot, Pencil, Play, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AgentEditor } from "@/components/agents/agent-editor";
import { AgentRunDialog } from "@/components/agents/agent-run-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import type { Agent } from "@/lib/api/types";
import { useAgents, useDeleteAgent } from "@/lib/hooks";

export default function AgentsPage() {
  const agents = useAgents();
  const deleteAgent = useDeleteAgent();
  const [editorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState<Agent | null>(null);
  const [runAgent, setRunAgent] = useState<Agent | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<Agent | null>(null);

  const toolCatalog = agents.data?.tool_catalog ?? {};

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Agents</h1>
          <p className="text-sm text-muted-foreground">
            Build custom AI agents that work over your knowledge base. Writes are always
            drafts — you review and publish.
          </p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setEditing(null);
            setEditorOpen(true);
          }}
        >
          <Plus /> New agent
        </Button>
      </div>

      {agents.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-44 w-full" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {agents.data?.items.map((agent) => (
            <Card key={agent.id} className="flex flex-col">
              <CardContent className="flex flex-1 flex-col p-5">
                <div className="flex items-start justify-between">
                  <div className="text-3xl">{agent.icon ?? <Bot className="h-7 w-7" />}</div>
                  <div className="flex gap-1">
                    {agent.is_template && <Badge variant="secondary">Template</Badge>}
                    <Badge variant={agent.output_type === "draft" ? "default" : "outline"}>
                      {agent.output_type === "draft" ? "drafts" : "answers"}
                    </Badge>
                  </div>
                </div>
                <div className="mt-2 font-semibold">{agent.name}</div>
                <p className="mt-1 line-clamp-2 flex-1 text-sm text-muted-foreground">
                  {agent.description ?? agent.goal}
                </p>
                <div className="mt-2 flex flex-wrap gap-1">
                  {agent.tools.map((tool) => (
                    <Badge key={tool} variant="secondary" className="text-[10px]">
                      {toolCatalog[tool]?.label ?? tool}
                    </Badge>
                  ))}
                  {agent.tasks.length > 0 && (
                    <Badge variant="outline" className="text-[10px]">
                      {agent.tasks.length}-step pipeline
                    </Badge>
                  )}
                </div>
                <div className="mt-4 flex gap-2">
                  <Button size="sm" className="flex-1" onClick={() => setRunAgent(agent)}>
                    <Play /> Run
                  </Button>
                  <Button
                    size="icon"
                    variant="secondary"
                    aria-label="Edit agent"
                    onClick={() => {
                      setEditing(agent);
                      setEditorOpen(true);
                    }}
                  >
                    <Pencil />
                  </Button>
                  <Button
                    size="icon"
                    variant="ghost"
                    aria-label="Delete agent"
                    onClick={() => setConfirmDelete(agent)}
                  >
                    <Trash2 className="text-destructive" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <AgentEditor
        open={editorOpen}
        onClose={() => setEditorOpen(false)}
        agent={editing}
        toolCatalog={toolCatalog}
      />
      <AgentRunDialog agent={runAgent} onClose={() => setRunAgent(null)} />

      <Dialog open={!!confirmDelete} onOpenChange={(open) => !open && setConfirmDelete(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete agent &ldquo;{confirmDelete?.name}&rdquo;?</DialogTitle>
            <DialogDescription>
              Its past runs and any draft notes it created are kept.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end">
            <Button
              variant="destructive"
              onClick={() =>
                confirmDelete &&
                deleteAgent.mutate(confirmDelete.id, {
                  onSuccess: () => setConfirmDelete(null),
                })
              }
            >
              Delete agent
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
