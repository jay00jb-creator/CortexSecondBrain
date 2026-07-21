import Cookies from "js-cookie";

import { useWorkspaceStore } from "@/lib/stores/workspace";

const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export const TOKEN_COOKIE = "cortex_token";

export class ApiError extends Error {
  status: number;
  title: string;
  detail: string;

  constructor(status: number, title: string, detail: string) {
    super(detail || title);
    this.status = status;
    this.title = title;
    this.detail = detail;
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  formData?: FormData;
  params?: Record<string, string | number | undefined>;
  auth?: boolean;
  workspace?: boolean;
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = "GET",
    body,
    formData,
    params,
    auth = true,
    workspace = true,
  } = options;

  const headers: Record<string, string> = {};
  if (auth) {
    const token = Cookies.get(TOKEN_COOKIE);
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }
  if (workspace) {
    const workspaceId = useWorkspaceStore.getState().workspaceId;
    if (workspaceId) headers["X-Workspace-Id"] = workspaceId;
  }
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const url = new URL(BASE_URL + path);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== "") url.searchParams.set(key, String(value));
    }
  }

  const response = await fetch(url.toString(), {
    method,
    headers,
    body: formData ?? (body !== undefined ? JSON.stringify(body) : undefined),
  });

  if (response.status === 401 && auth && typeof window !== "undefined") {
    Cookies.remove(TOKEN_COOKIE);
    window.location.href = "/signin";
  }

  if (!response.ok) {
    let title = response.statusText;
    let detail = "";
    try {
      const problem = await response.json();
      title = problem.title ?? title;
      detail = problem.detail ?? "";
    } catch {
      // non-JSON error body
    }
    throw new ApiError(response.status, title, detail);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
