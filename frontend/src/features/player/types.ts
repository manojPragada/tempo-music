export type PlayerStatus =
  | "idle"
  | "loading"
  | "buffering"
  | "playing"
  | "paused"
  | "ended"
  | "error";

export type RepeatMode = "off" | "all" | "one";

export interface QueueItem {
  uid: string; // unique per queue entry (same track can appear twice)
  trackId: string;
  videoId: string;
  title: string;
  artists: string[];
  thumbnail: string | null;
  durationMs: number | null;
  source: string; // search|album|playlist|radio|mix|recs|queue|artist
  sourceRef?: string;
}

/** YouTube IFrame player error codes (§10.4). */
export const YT_UNPLAYABLE = new Set([100, 101, 150]);
