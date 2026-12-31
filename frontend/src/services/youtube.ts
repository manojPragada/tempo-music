/**
 * Loads the YouTube IFrame API once and creates a single player.
 *
 * Compliance (§10.1): the player is created once and never destroyed/remounted;
 * it is moved with CSS, never hidden or shrunk below 200×200, and never
 * overlaid. We never call the removed quality APIs.
 */

// Minimal typings for the slice of the IFrame API we use.
export interface YTPlayer {
  loadVideoById(id: string): void;
  cueVideoById(id: string): void;
  playVideo(): void;
  pauseVideo(): void;
  seekTo(seconds: number, allowSeekAhead: boolean): void;
  setVolume(volume: number): void;
  mute(): void;
  unMute(): void;
  getCurrentTime(): number;
  getDuration(): number;
  getVideoLoadedFraction(): number;
  getPlayerState(): number;
  setSize(width: number, height: number): void;
}

export const YT_STATE = {
  UNSTARTED: -1,
  ENDED: 0,
  PLAYING: 1,
  PAUSED: 2,
  BUFFERING: 3,
  CUED: 5,
} as const;

interface YTNamespace {
  Player: new (el: HTMLElement | string, opts: unknown) => YTPlayer;
}

declare global {
  interface Window {
    YT?: YTNamespace;
    onYouTubeIframeAPIReady?: () => void;
  }
}

let apiPromise: Promise<YTNamespace> | null = null;

export function loadYouTubeApi(): Promise<YTNamespace> {
  if (apiPromise) return apiPromise;
  apiPromise = new Promise((resolve) => {
    if (window.YT?.Player) {
      resolve(window.YT);
      return;
    }
    window.onYouTubeIframeAPIReady = () => resolve(window.YT as YTNamespace);
    const tag = document.createElement("script");
    tag.src = "https://www.youtube.com/iframe_api";
    document.head.appendChild(tag);
  });
  return apiPromise;
}

export interface PlayerCallbacks {
  onReady: () => void;
  onStateChange: (state: number) => void;
  onError: (code: number) => void;
  onPlaybackQualityChange?: (quality: string) => void;
}

export async function createPlayer(
  el: HTMLElement,
  originUrl: string,
  cb: PlayerCallbacks,
  size?: { width: number; height: number },
): Promise<YTPlayer> {
  const YT = await loadYouTubeApi();
  return new Promise((resolve) => {
    const player = new YT.Player(el, {
      // The embedded player lays its video out at *creation* size and does not
      // relayout a playing video on resize, so we create it at a device-based
      // 16:9 size (never the small docked size) — otherwise a square source
      // stays pinned top-left when the box later grows. CSS then scales the
      // iframe to whatever box it currently occupies.
      width: size?.width ?? 1280,
      height: size?.height ?? 720,
      playerVars: {
        controls: 0,
        playsinline: 1,
        rel: 0,
        enablejsapi: 1,
        origin: originUrl,
        widget_referrer: originUrl,
        fs: 0,
        iv_load_policy: 3,
      },
      events: {
        onReady: () => {
          cb.onReady();
          resolve(player);
        },
        onStateChange: (e: { data: number }) => cb.onStateChange(e.data),
        onError: (e: { data: number }) => cb.onError(e.data),
        onPlaybackQualityChange: (e: { data: string }) =>
          cb.onPlaybackQualityChange?.(e.data),
      },
    });
  });
}
