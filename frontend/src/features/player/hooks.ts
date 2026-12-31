import { useEffect } from "react";
import { controller } from "./controller";
import { loadSession, saveSession } from "./persistence";
import { usePlayerStore } from "./playerStore";
import { useQueueStore } from "./queueStore";

/** Restore the last session (paused) once on mount. */
export function useSessionResume(): void {
  useEffect(() => {
    const saved = loadSession();
    if (saved && useQueueStore.getState().queue.length === 0) {
      controller.resume(saved.queue, saved.index);
      useQueueStore.setState({ shuffle: saved.shuffle, repeat: saved.repeat });
    }
  }, []);
}

/** Persist queue + position every 5 s and when the page is hidden (§10.2). */
export function useSessionPersistence(): void {
  useEffect(() => {
    const persist = () => {
      const q = useQueueStore.getState();
      saveSession({
        queue: q.queue,
        index: q.index,
        position: usePlayerStore.getState().position,
        shuffle: q.shuffle,
        repeat: q.repeat,
      });
    };
    const interval = setInterval(persist, 5000);
    const onHide = () => {
      if (document.visibilityState === "hidden") persist();
    };
    document.addEventListener("visibilitychange", onHide);
    window.addEventListener("pagehide", persist);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", onHide);
      window.removeEventListener("pagehide", persist);
    };
  }, []);
}

/**
 * Hold a screen wake lock while audio is playing, so the phone doesn't auto-lock
 * and suspend the embedded player (iOS 16.4+, Android Chrome). This only prevents
 * the screen from turning *itself* off while the app is open and playing — it does
 * NOT enable true background playback: iOS suspends the page the moment the app is
 * backgrounded or the screen is locked manually, and no web technique can keep an
 * embedded YouTube iframe playing through that.
 */
export function useWakeLock(): void {
  const status = usePlayerStore((s) => s.status);
  useEffect(() => {
    const active = status === "playing" || status === "buffering";
    if (!active || !("wakeLock" in navigator)) return;
    let sentinel: WakeLockSentinel | null = null;
    let cancelled = false;
    const acquire = async () => {
      try {
        const s = await navigator.wakeLock.request("screen");
        if (cancelled) void s.release().catch(() => {});
        else sentinel = s;
      } catch {
        /* denied (low battery, permission) — ignore */
      }
    };
    void acquire();
    // The OS drops the lock when the tab is hidden; re-acquire when visible.
    const onVisible = () => {
      if (document.visibilityState === "visible" && !cancelled) void acquire();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVisible);
      void sentinel?.release().catch(() => {});
    };
  }, [status]);
}

/** Desktop keyboard shortcuts (§10.7). */
export function useKeyboardShortcuts(focusSearch: () => void): void {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.isContentEditable)) {
        return;
      }
      switch (e.key) {
        case " ":
          e.preventDefault();
          controller.togglePlay();
          break;
        case "ArrowLeft":
          if (e.shiftKey) void controller.prev();
          else controller.seek(Math.max(0, usePlayerStore.getState().position - 5));
          break;
        case "ArrowRight":
          if (e.shiftKey) void controller.next();
          else controller.seek(usePlayerStore.getState().position + 5);
          break;
        case "ArrowUp":
          controller.setVolume(usePlayerStore.getState().volume + 5);
          break;
        case "ArrowDown":
          controller.setVolume(usePlayerStore.getState().volume - 5);
          break;
        case "m":
        case "M":
          controller.toggleMute();
          break;
        case "/":
          e.preventDefault();
          focusSearch();
          break;
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [focusSearch]);
}
