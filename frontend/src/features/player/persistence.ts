import type { QueueItem, RepeatMode } from "./types";

const KEY = "tempo.session.v1";

export interface SavedSession {
  queue: QueueItem[];
  index: number;
  position: number;
  shuffle: boolean;
  repeat: RepeatMode;
}

export function saveSession(s: SavedSession): void {
  try {
    if (s.queue.length) localStorage.setItem(KEY, JSON.stringify(s));
    else localStorage.removeItem(KEY);
  } catch {
    /* storage full or unavailable */
  }
}

export function loadSession(): SavedSession | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as SavedSession;
    if (!Array.isArray(parsed.queue) || parsed.queue.length === 0) return null;
    return parsed;
  } catch {
    return null;
  }
}
