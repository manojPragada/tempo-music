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
      controller.resume(saved.queue, saved.index, saved.position);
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
