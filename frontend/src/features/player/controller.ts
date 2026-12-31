import { api } from "@/services/api";
import { createPlayer, YT_STATE, type YTPlayer } from "@/services/youtube";
import { setMediaSession, setPositionState } from "@/services/mediaSession";
import { EventReporter } from "./eventReporter";
import { usePlayerStore } from "./playerStore";
import { useQueueStore } from "./queueStore";
import { YT_UNPLAYABLE, type QueueItem } from "./types";

const RETRYABLE_ONCE = new Set([5]);

class PlayerController {
  private player: YTPlayer | null = null;
  private readonly reporter = new EventReporter();
  private pollTimer: ReturnType<typeof setInterval> | null = null;
  private currentSource = "queue";
  private retriedVideo: string | null = null;
  private pendingLoad = false;
  // Set by resume(): the queue is restored but no video is cued. The first
  // play() then loads the current track fresh (loadVideoById), which is the
  // proven path — cueVideoById can spuriously fire onError → skip.
  private needsLoad = false;
  private radioFilling = false;

  get ready(): boolean {
    return this.player !== null;
  }

  async attach(el: HTMLElement): Promise<void> {
    if (this.player) return;
    const origin = window.location.origin;
    this.player = await createPlayer(el, origin, {
      onReady: () => {
        this.restoreVolume();
        if (this.pendingLoad) {
          this.pendingLoad = false;
          void this.loadCurrent();
        }
      },
      onStateChange: (s) => this.onStateChange(s),
      onError: (code) => void this.onError(code),
    });
    window.addEventListener("pagehide", () => this.reporter.beacon("paused_out"));
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") void this.reporter.finish("paused_out");
    });
  }

  private restoreVolume(): void {
    const { volume, muted } = usePlayerStore.getState();
    this.player?.setVolume(volume);
    if (muted) this.player?.mute();
  }

  // --- transport -----------------------------------------------------------

  playQueue(items: QueueItem[], startIndex: number, source: string): void {
    this.currentSource = source;
    useQueueStore.getState().setQueue(items, startIndex);
    usePlayerStore.getState().setStatus("loading");
    if (this.player) {
      void this.loadCurrent();
    } else {
      // Player not attached yet (first ever play). PlayerHost mounts when
      // status leaves "idle" and attaches; onReady then loads.
      this.pendingLoad = true;
    }
  }

  playOne(item: QueueItem, source: string): void {
    this.playQueue([item], 0, source);
  }

  /** Restore a saved session, cued and paused. We deliberately cue at 0 and do
   * NOT seek: calling seekTo on a freshly cued video makes YouTube start playing
   * on its own (and, with a restored position, could fire a spurious ENDED and
   * skip the track). The queue + current track are restored; playback waits for
   * the user to press play. */
  resume(items: QueueItem[], index: number): void {
    useQueueStore.getState().setQueue(items, index);
    const item = useQueueStore.getState().current();
    if (!item) return;
    usePlayerStore.getState().setStatus("paused");
    usePlayerStore.getState().setPosition(0);
    usePlayerStore.getState().setDuration((item.durationMs ?? 0) / 1000);
    // Don't cue — load on the first play (see needsLoad). PlayerHost mounts
    // because status left "idle"; the player sits ready with nothing loaded.
    this.needsLoad = true;
  }

  private async loadCurrent(): Promise<void> {
    const item = useQueueStore.getState().current();
    if (!item || !this.player) return;
    this.retriedVideo = null;
    usePlayerStore.getState().setStatus("loading");
    usePlayerStore.getState().setPosition(0);
    usePlayerStore.getState().setDuration((item.durationMs ?? 0) / 1000);
    this.player.loadVideoById(item.videoId);
    setMediaSession(item, {
      play: () => this.play(),
      pause: () => this.pause(),
      next: () => this.next(),
      prev: () => this.prev(),
      seek: (t) => this.seek(t),
    });
    await this.reporter.begin(item, this.currentSource, item.sourceRef);
    this.startPolling();
  }

  play(): void {
    // After a session resume nothing is loaded yet: load the current track
    // fresh on the first play rather than cueing (avoids a spurious skip).
    if (this.needsLoad) {
      this.needsLoad = false;
      if (this.player) void this.loadCurrent();
      else this.pendingLoad = true;
      return;
    }
    this.player?.playVideo();
  }

  pause(): void {
    this.player?.pauseVideo();
  }

  togglePlay(): void {
    const { status } = usePlayerStore.getState();
    if (status === "playing" || status === "buffering") this.pause();
    else this.play();
  }

  async next(auto = false): Promise<void> {
    await this.reporter.finish(auto ? "completed" : "next");
    const nextItem = useQueueStore.getState().next(auto);
    if (nextItem === null) {
      // Queue exhausted — extend it with an autoplay radio seeded by the last
      // track, so playback keeps going (§8.6).
      if (await this.fillRadio()) {
        const n = useQueueStore.getState().next(auto);
        if (n) {
          this.currentSource = "radio";
          void this.loadCurrent();
          return;
        }
      }
      usePlayerStore.getState().setStatus("ended");
      return;
    }
    void this.loadCurrent();
  }

  /** Append recommended tracks after the current one. Returns true if any were
   * added. Deduped against what is already queued; guarded against re-entry. */
  private async fillRadio(): Promise<boolean> {
    if (this.radioFilling) return false;
    const seed = useQueueStore.getState().current();
    if (!seed) return false;
    this.radioFilling = true;
    try {
      const res = await api<{ tracks: Parameters<typeof toQueueItem>[0][] }>(
        `/recs/up-next?seed=${encodeURIComponent(seed.trackId)}`,
      );
      const existing = new Set(useQueueStore.getState().queue.map((q) => q.trackId));
      const items = res.tracks
        .map((t) => toQueueItem(t))
        .filter((x): x is QueueItem => x !== null && !existing.has(x.trackId));
      for (const it of items) {
        it.source = "radio";
        useQueueStore.getState().addToQueue(it);
      }
      return items.length > 0;
    } catch {
      return false;
    } finally {
      this.radioFilling = false;
    }
  }

  async prev(): Promise<void> {
    const pos = usePlayerStore.getState().position;
    const result = useQueueStore.getState().prev(pos);
    if (result === "restart") {
      this.seek(0);
      this.play();
      return;
    }
    if (result === null) return;
    await this.reporter.finish("prev");
    void this.loadCurrent();
  }

  async jumpTo(uid: string): Promise<void> {
    await this.reporter.finish("next");
    const item = useQueueStore.getState().jumpTo(uid);
    if (!item) return;
    void this.loadCurrent();
  }

  seek(seconds: number): void {
    this.player?.seekTo(seconds, true);
    usePlayerStore.getState().setPosition(seconds);
  }

  setVolume(v: number): void {
    usePlayerStore.getState().setVolume(v);
    this.player?.setVolume(v);
  }

  toggleMute(): void {
    const next = !usePlayerStore.getState().muted;
    usePlayerStore.getState().toggleMute();
    if (next) this.player?.mute();
    else this.player?.unMute();
  }

  // --- YT events -------------------------------------------------------------

  private onStateChange(state: number): void {
    const store = usePlayerStore.getState();
    switch (state) {
      case YT_STATE.PLAYING: {
        store.setStatus("playing");
        store.setAutoplayBlocked(false);
        // Resumed-from-cue playback has no event yet; start one.
        if (!this.reporter.active) {
          const item = useQueueStore.getState().current();
          if (item) void this.reporter.begin(item, this.currentSource, item.sourceRef);
        }
        this.reporter.markPlaying();
        break;
      }
      case YT_STATE.CUED:
        store.setStatus("paused");
        break;
      case YT_STATE.PAUSED:
        store.setStatus("paused");
        this.reporter.markStopped();
        break;
      case YT_STATE.BUFFERING:
        store.setStatus("buffering");
        this.reporter.markStopped();
        break;
      case YT_STATE.ENDED: {
        this.reporter.markStopped();
        // Guard against a spurious ENDED that fires well before the real end
        // (e.g. right after a restore seek), which would skip the track.
        const t = this.player?.getCurrentTime() ?? 0;
        const d = this.player?.getDuration() ?? 0;
        if (!d || t >= d - 3) void this.next(true);
        break;
      }
    }
  }

  private async onError(code: number): Promise<void> {
    const item = useQueueStore.getState().current();
    if (!item) return;

    if (RETRYABLE_ONCE.has(code) && this.retriedVideo !== item.videoId) {
      this.retriedVideo = item.videoId;
      this.player?.loadVideoById(item.videoId);
      return;
    }

    if (YT_UNPLAYABLE.has(code) || code === 2 || code === 5) {
      try {
        const nextSrc = await api<{ video_id: string | null; kind: string | null }>(
          `/tracks/${item.trackId}/source-failed`,
          { method: "POST", body: JSON.stringify({ video_id: item.videoId, code }) },
        );
        if (nextSrc.video_id) {
          item.videoId = nextSrc.video_id;
          this.player?.loadVideoById(nextSrc.video_id);
          return;
        }
      } catch {
        /* fall through to skip */
      }
    }
    usePlayerStore.getState().setStatus("error");
    void this.next(false);
  }

  // --- time polling ----------------------------------------------------------

  private startPolling(): void {
    if (this.pollTimer) return;
    this.pollTimer = setInterval(() => {
      if (!this.player) return;
      const store = usePlayerStore.getState();
      if (store.status === "playing") {
        const t = this.player.getCurrentTime();
        const d = this.player.getDuration();
        store.setPosition(t);
        if (d && d !== store.duration) store.setDuration(d);
        store.setBuffered(this.player.getVideoLoadedFraction());
        setPositionState(d, t);
      }
    }, 250);
  }
}

export const controller = new PlayerController();

/** Build a QueueItem from a search/track result. */
export function toQueueItem(r: {
  id: string;
  video_id?: string | null;
  title: string | null;
  artists?: string[];
  thumbnail?: string | null;
  duration_ms?: number | null;
}): QueueItem | null {
  if (!r.video_id) return null;
  return {
    uid: `${r.id}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
    trackId: r.id,
    videoId: r.video_id,
    title: r.title ?? "Unknown",
    artists: r.artists ?? [],
    thumbnail: r.thumbnail ?? null,
    durationMs: r.duration_ms ?? null,
    source: "search",
  };
}
