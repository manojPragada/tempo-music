import { create } from "zustand";
import type { QueueItem, RepeatMode } from "./types";

let uidCounter = 0;
export function makeUid(): string {
  uidCounter += 1;
  return `q${Date.now().toString(36)}-${uidCounter}`;
}

function fisherYates<T>(arr: T[]): T[] {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

export interface QueueState {
  queue: QueueItem[];
  index: number; // -1 when empty
  shuffle: boolean;
  repeat: RepeatMode;
  /** Original order, kept so shuffle can be undone. */
  originalOrder: QueueItem[] | null;

  current: () => QueueItem | null;
  setQueue: (items: QueueItem[], startIndex?: number) => void;
  playNext: (item: QueueItem) => void;
  addToQueue: (item: QueueItem) => void;
  removeAt: (uid: string) => void;
  reorder: (from: number, to: number) => void;
  clearUpcoming: () => void;
  next: (auto?: boolean) => QueueItem | null;
  prev: (positionSec: number) => QueueItem | null | "restart";
  toggleShuffle: () => void;
  cycleRepeat: () => void;
  jumpTo: (uid: string) => QueueItem | null;
}

export const useQueueStore = create<QueueState>((set, get) => ({
  queue: [],
  index: -1,
  shuffle: false,
  repeat: "off",
  originalOrder: null,

  current: () => {
    const { queue, index } = get();
    return index >= 0 && index < queue.length ? queue[index] : null;
  },

  setQueue: (items, startIndex = 0) =>
    set({
      queue: items,
      index: items.length ? Math.min(Math.max(startIndex, 0), items.length - 1) : -1,
      originalOrder: null,
      shuffle: false,
    }),

  playNext: (item) =>
    set((s) => {
      const queue = s.queue.slice();
      const at = s.index < 0 ? 0 : s.index + 1;
      queue.splice(at, 0, item);
      return { queue, index: s.index < 0 ? 0 : s.index };
    }),

  addToQueue: (item) =>
    set((s) => ({ queue: [...s.queue, item], index: s.index < 0 ? 0 : s.index })),

  removeAt: (uid) =>
    set((s) => {
      const pos = s.queue.findIndex((q) => q.uid === uid);
      if (pos < 0) return s;
      const queue = s.queue.slice();
      queue.splice(pos, 1);
      let index = s.index;
      if (pos < s.index) index -= 1;
      else if (pos === s.index) index = Math.min(index, queue.length - 1);
      return { queue, index };
    }),

  reorder: (from, to) =>
    set((s) => {
      if (from === to || from < 0 || to < 0) return s;
      const queue = s.queue.slice();
      const [moved] = queue.splice(from, 1);
      queue.splice(to, 0, moved);
      // Keep the playing track selected.
      const currentUid = s.queue[s.index]?.uid;
      const index = currentUid ? queue.findIndex((q) => q.uid === currentUid) : s.index;
      return { queue, index };
    }),

  clearUpcoming: () =>
    set((s) => ({ queue: s.queue.slice(0, s.index + 1) })),

  next: (auto = false) => {
    const s = get();
    if (!s.queue.length) return null;
    if (s.repeat === "one" && auto) {
      return s.queue[s.index] ?? null;
    }
    if (s.index + 1 < s.queue.length) {
      const index = s.index + 1;
      set({ index });
      return s.queue[index];
    }
    if (s.repeat === "all") {
      set({ index: 0 });
      return s.queue[0];
    }
    return null; // end of queue
  },

  prev: (positionSec) => {
    const s = get();
    if (!s.queue.length) return null;
    if (positionSec > 3) return "restart";
    if (s.index > 0) {
      const index = s.index - 1;
      set({ index });
      return s.queue[index];
    }
    if (s.repeat === "all") {
      const index = s.queue.length - 1;
      set({ index });
      return s.queue[index];
    }
    return "restart";
  },

  toggleShuffle: () =>
    set((s) => {
      if (!s.shuffle) {
        const current = s.queue[s.index] ?? null;
        const rest = s.queue.filter((_, i) => i !== s.index);
        const shuffled = current ? [current, ...fisherYates(rest)] : fisherYates(rest);
        return { shuffle: true, originalOrder: s.queue, queue: shuffled, index: current ? 0 : -1 };
      }
      // Restore original order, keeping the current track selected.
      const original = s.originalOrder ?? s.queue;
      const currentUid = s.queue[s.index]?.uid;
      const index = currentUid ? original.findIndex((q) => q.uid === currentUid) : s.index;
      return { shuffle: false, originalOrder: null, queue: original, index };
    }),

  cycleRepeat: () =>
    set((s) => ({
      repeat: s.repeat === "off" ? "all" : s.repeat === "all" ? "one" : "off",
    })),

  jumpTo: (uid) => {
    const s = get();
    const index = s.queue.findIndex((q) => q.uid === uid);
    if (index < 0) return null;
    set({ index });
    return s.queue[index];
  },
}));
