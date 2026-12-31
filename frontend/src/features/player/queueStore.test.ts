import { beforeEach, describe, expect, it } from "vitest";
import { makeUid, useQueueStore } from "./queueStore";
import { PlayedMsAccumulator } from "./playerStore";
import type { QueueItem } from "./types";

function item(title: string): QueueItem {
  return {
    uid: makeUid(),
    trackId: `t-${title}`,
    videoId: `v-${title}`,
    title,
    artists: ["A"],
    thumbnail: null,
    durationMs: 200000,
    source: "search",
  };
}

function reset() {
  useQueueStore.setState({ queue: [], index: -1, shuffle: false, repeat: "off", originalOrder: null });
}

describe("queueStore", () => {
  beforeEach(reset);

  it("sets a queue and reports current", () => {
    const s = useQueueStore.getState();
    s.setQueue([item("a"), item("b"), item("c")], 1);
    expect(useQueueStore.getState().current()?.title).toBe("b");
  });

  it("next advances and stops at the end unless repeat all", () => {
    const s = useQueueStore.getState();
    s.setQueue([item("a"), item("b")], 0);
    expect(useQueueStore.getState().next()?.title).toBe("b");
    expect(useQueueStore.getState().next()).toBeNull(); // end of queue

    useQueueStore.getState().cycleRepeat(); // all
    expect(useQueueStore.getState().repeat).toBe("all");
    expect(useQueueStore.getState().next()?.title).toBe("a"); // wraps
  });

  it("repeat one replays the same track on auto-advance only", () => {
    const s = useQueueStore.getState();
    s.setQueue([item("a"), item("b")], 0);
    useQueueStore.setState({ repeat: "one" });
    expect(useQueueStore.getState().next(true)?.title).toBe("a"); // auto: same
    expect(useQueueStore.getState().next(false)?.title).toBe("b"); // manual: advance
  });

  it("prev restarts when >3s, else goes back", () => {
    const s = useQueueStore.getState();
    s.setQueue([item("a"), item("b")], 1);
    expect(useQueueStore.getState().prev(5)).toBe("restart");
    const back = useQueueStore.getState().prev(1);
    expect(back).not.toBe("restart");
    expect((back as QueueItem).title).toBe("a");
  });

  it("shuffle keeps the current track first and restores original order", () => {
    const items = ["a", "b", "c", "d", "e"].map(item);
    const s = useQueueStore.getState();
    s.setQueue(items, 2); // current = c
    useQueueStore.getState().toggleShuffle();
    const shuffled = useQueueStore.getState();
    expect(shuffled.shuffle).toBe(true);
    expect(shuffled.current()?.title).toBe("c");

    useQueueStore.getState().toggleShuffle();
    const restored = useQueueStore.getState();
    expect(restored.shuffle).toBe(false);
    expect(restored.queue.map((q) => q.title)).toEqual(["a", "b", "c", "d", "e"]);
    expect(restored.current()?.title).toBe("c");
  });

  it("removeAt keeps the playing track selected", () => {
    const items = ["a", "b", "c"].map(item);
    const s = useQueueStore.getState();
    s.setQueue(items, 2); // current = c
    useQueueStore.getState().removeAt(items[0].uid); // remove a
    const st = useQueueStore.getState();
    expect(st.current()?.title).toBe("c");
    expect(st.queue.length).toBe(2);
  });
});

describe("PlayedMsAccumulator", () => {
  it("counts only real playing time", () => {
    const acc = new PlayedMsAccumulator();
    acc.playing(1000);
    acc.stopped(4000); // +3000
    acc.playing(10000);
    acc.stopped(12000); // +2000
    expect(acc.elapsedMs(99999)).toBe(5000); // paused gaps excluded
  });

  it("includes the live segment while playing", () => {
    const acc = new PlayedMsAccumulator();
    acc.playing(1000);
    expect(acc.elapsedMs(3000)).toBe(2000);
  });
});
