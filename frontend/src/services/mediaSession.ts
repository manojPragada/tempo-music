import type { QueueItem } from "@/features/player/types";

interface Handlers {
  play: () => void;
  pause: () => void;
  next: () => void;
  prev: () => void;
  seek: (time: number) => void;
}

export function setMediaSession(item: QueueItem, h: Handlers): void {
  if (!("mediaSession" in navigator)) return;
  const artwork = item.thumbnail
    ? [96, 256, 512].map((s) => ({
        src: item.thumbnail as string,
        sizes: `${s}x${s}`,
        type: "image/jpeg",
      }))
    : [];
  navigator.mediaSession.metadata = new MediaMetadata({
    title: item.title,
    artist: item.artists.join(", "),
    artwork,
  });
  const set = (action: MediaSessionAction, handler: MediaSessionActionHandler) => {
    try {
      navigator.mediaSession.setActionHandler(action, handler);
    } catch {
      /* unsupported action */
    }
  };
  set("play", h.play);
  set("pause", h.pause);
  set("previoustrack", h.prev);
  set("nexttrack", h.next);
  set("seekto", (details: MediaSessionActionDetails) => {
    if (details.seekTime != null) h.seek(details.seekTime);
  });
  set("seekbackward", () => h.seek(0));
}

export function setPositionState(duration: number, position: number): void {
  if (!("mediaSession" in navigator) || !duration) return;
  try {
    navigator.mediaSession.setPositionState({
      duration,
      position: Math.min(position, duration),
      playbackRate: 1,
    });
  } catch {
    /* some platforms reject */
  }
}
