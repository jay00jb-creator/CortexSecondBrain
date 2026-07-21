import Cookies from "js-cookie";

import { api, TOKEN_COOKIE } from "@/lib/api/client";
import type { MeOut, RegisterOut, TokenOut } from "@/lib/api/types";
import { useWorkspaceStore } from "@/lib/stores/workspace";

export async function signIn(email: string, password: string): Promise<MeOut> {
  const token = await api<TokenOut>("/auth/token", {
    method: "POST",
    body: { email, password },
    auth: false,
    workspace: false,
  });
  Cookies.set(TOKEN_COOKIE, token.access_token, {
    expires: token.expires_in / 86400,
    sameSite: "lax",
    secure: window.location.protocol === "https:",
  });
  const me = await api<MeOut>("/me", { workspace: false });
  const first = me.memberships[0];
  if (first) {
    useWorkspaceStore
      .getState()
      .setWorkspace(first.workspace.id, first.workspace.name, first.role);
  }
  return me;
}

export async function signUp(
  email: string,
  password: string,
  displayName: string
): Promise<RegisterOut> {
  return api<RegisterOut>("/auth/register", {
    method: "POST",
    body: { email, password, display_name: displayName },
    auth: false,
    workspace: false,
  });
}

export function signOut(): void {
  Cookies.remove(TOKEN_COOKIE);
  useWorkspaceStore.getState().clear();
  window.location.href = "/signin";
}
