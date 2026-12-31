import { api } from "@/services/api";
import { PlayedMsAccumulator } from "./playerStore";
import type { QueueItem } from "./types";

/**
 * Reports play events (§10.9): POST on first play, batched PATCH every 30 s,
 * a final PATCH on end/skip/replace, and a sendBeacon on page hide. played_ms
 * counts real playing time only (via PlayedMsAccumulator).
 */
export class EventReporter {
  private eventId: number | null = null;
  private readonly acc = new PlayedMsAccumulator();
  private flushTimer: ReturnType<typeof setInterval> | null = null;

  async begin(item: QueueItem, source: string, sourceRef?: string): Promise<void> {
    await this.finish("replaced");
    this.acc.reset();
    try {
      const resp = await api<{ event_id: number }>("/events/play", {
        method: "POST",
        body: JSON.stringify({
          track_id: item.trackId,
          video_id: item.videoId,
          source,
          source_ref: sourceRef,
          duration_ms: item.durationMs,
          hour_local: new Date().getHours(),
          dow_local: (new Date().getDay() + 6) % 7, // Mon=0..Sun=6
        }),
      });
      this.eventId = resp.event_id;
    } catch {
      this.eventId = null;
    }
    this.flushTimer = setInterval(() => void this.flush(), 30_000);
  }

  get active(): boolean {
    return this.eventId !== null;
  }

  markPlaying(): void {
    this.acc.playing();
  }

  markStopped(): void {
    this.acc.stopped();
  }

  private async flush(): Promise<void> {
    if (this.eventId === null) return;
    try {
      await api(`/events/play/${this.eventId}`, {
        method: "PATCH",
        body: JSON.stringify({ played_ms: this.acc.elapsedMs() }),
      });
    } catch {
      /* best effort */
    }
  }

  async finish(reason: string): Promise<void> {
    if (this.flushTimer) {
      clearInterval(this.flushTimer);
      this.flushTimer = null;
    }
    this.acc.stopped();
    const id = this.eventId;
    if (id === null) {
      this.eventId = null;
      return;
    }
    this.eventId = null;
    try {
      await api(`/events/play/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ played_ms: this.acc.elapsedMs(), end_reason: reason }),
      });
    } catch {
      /* best effort */
    }
  }

  /** Synchronous flush on page hide — survives unload. */
  beacon(reason: string): void {
    if (this.eventId === null) return;
    this.acc.stopped();
    const payload = JSON.stringify({
      event_id: this.eventId,
      played_ms: this.acc.elapsedMs(),
      end_reason: reason,
    });
    navigator.sendBeacon?.("/api/events/beacon", new Blob([payload], { type: "application/json" }));
  }
}
