import { create } from "zustand";
import type { PlayerStatus } from "./types";

export interface PlayerState {
  status: PlayerStatus;
  position: number; // seconds
  duration: number; // seconds
  bufferedFraction: number;
  volume: number; // 0..100
  muted: boolean;
  nowPlayingOpen: boolean;
  autoplayBlocked: boolean;

  setStatus: (s: PlayerStatus) => void;
  setPosition: (p: number) => void;
  setDuration: (d: number) => void;
  setBuffered: (f: number) => void;
  setVolume: (v: number) => void;
  toggleMute: () => void;
  setNowPlayingOpen: (open: boolean) => void;
  setAutoplayBlocked: (blocked: boolean) => void;
}

export const usePlayerStore = create<PlayerState>((set) => ({
  status: "idle",
  position: 0,
  duration: 0,
  bufferedFraction: 0,
  volume: 100,
  muted: false,
  nowPlayingOpen: false,
  autoplayBlocked: false,

  setStatus: (status) => set({ status }),
  setPosition: (position) => set({ position }),
  setDuration: (duration) => set({ duration }),
  setBuffered: (bufferedFraction) => set({ bufferedFraction }),
  setVolume: (volume) => set({ volume: Math.max(0, Math.min(100, volume)) }),
  toggleMute: () => set((s) => ({ muted: !s.muted })),
  setNowPlayingOpen: (nowPlayingOpen) => set({ nowPlayingOpen }),
  setAutoplayBlocked: (autoplayBlocked) => set({ autoplayBlocked }),
}));

/**
 * Accumulates real playing time for a track, excluding paused/buffering (§10.9).
 * Call `playing()`/`stopped()` on status transitions and read `elapsedMs()`.
 */
export class PlayedMsAccumulator {
  private accumulated = 0;
  private startedAt: number | null = null;

  reset(): void {
    this.accumulated = 0;
    this.startedAt = null;
  }

  playing(now: number = Date.now()): void {
    if (this.startedAt === null) this.startedAt = now;
  }

  stopped(now: number = Date.now()): void {
    if (this.startedAt !== null) {
      this.accumulated += now - this.startedAt;
      this.startedAt = null;
    }
  }

  elapsedMs(now: number = Date.now()): number {
    const live = this.startedAt !== null ? now - this.startedAt : 0;
    return this.accumulated + live;
  }
}
