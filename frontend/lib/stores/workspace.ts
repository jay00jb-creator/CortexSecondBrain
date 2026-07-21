import { create } from "zustand";
import { persist } from "zustand/middleware";

interface WorkspaceState {
  workspaceId: string | null;
  workspaceName: string | null;
  role: string | null;
  setWorkspace: (id: string, name: string, role: string) => void;
  clear: () => void;
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set) => ({
      workspaceId: null,
      workspaceName: null,
      role: null,
      setWorkspace: (workspaceId, workspaceName, role) =>
        set({ workspaceId, workspaceName, role }),
      clear: () => set({ workspaceId: null, workspaceName: null, role: null }),
    }),
    { name: "cortex-workspace" }
  )
);
