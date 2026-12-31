import { api, ApiException } from "@/services/api";

export interface User {
  id: string;
  username: string;
  display_name: string | null;
  is_admin: boolean;
}

export interface DeviceSession {
  id: string;
  created_at: number;
  last_seen_at: number;
  expires_at: number;
  user_agent: string | null;
  ip: string | null;
  device_label: string | null;
  current: boolean;
}

export function fetchMe(): Promise<User> {
  return api<User>("/auth/me");
}

export function login(username: string, password: string): Promise<User> {
  return api<User>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function logout(): Promise<void> {
  return api<void>("/auth/logout", { method: "POST" });
}

export function listSessions(): Promise<DeviceSession[]> {
  return api<DeviceSession[]>("/auth/sessions");
}

export function revokeSession(id: string): Promise<void> {
  return api<void>(`/auth/sessions/${id}`, { method: "DELETE" });
}

/** Seconds to wait when a 429 is returned (from the Retry-After header). */
export function retryAfterSeconds(err: unknown): number {
  if (err instanceof ApiException && err.status === 429) {
    return err.retryAfter || 60;
  }
  return 0;
}
