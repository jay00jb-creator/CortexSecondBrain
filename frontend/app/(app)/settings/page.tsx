"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

import { AIModelsCard } from "@/components/settings/ai-models-card";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useMe } from "@/lib/hooks";
import { useWorkspaceStore } from "@/lib/stores/workspace";

export default function SettingsPage() {
  const { data: me } = useMe();
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  const { workspaceName, role } = useWorkspaceStore();

  useEffect(() => setMounted(true), []);

  const selectClass =
    "h-9 rounded-md border border-input bg-card px-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>

      <AIModelsCard isAdmin={role === "admin" || role === "owner"} />

      <Card>
        <CardHeader>
          <CardTitle>Profile</CardTitle>
          <CardDescription>Your account details.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label>Name</Label>
            <Input value={me?.user.display_name ?? ""} disabled />
          </div>
          <div className="space-y-1.5">
            <Label>Email</Label>
            <Input value={me?.user.email ?? ""} disabled />
          </div>
          <p className="text-xs text-muted-foreground">
            Profile editing arrives in a later phase.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Workspace</CardTitle>
          <CardDescription>The workspace you are currently working in.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <div className="font-medium">{workspaceName ?? "—"}</div>
              <div className="text-xs text-muted-foreground">Your role</div>
            </div>
            <Badge>{role ?? "—"}</Badge>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
          <CardDescription>Choose how Cortex looks.</CardDescription>
        </CardHeader>
        <CardContent>
          {mounted && (
            <select
              className={selectClass}
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
            >
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
