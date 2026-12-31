import { useState } from "react";
import { useDrag } from "@use-gesture/react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import {
  AudioLines,
  ChevronDown,
  Maximize2,
  Pause,
  Play,
  Repeat,
  Repeat1,
  Shuffle,
  SkipBack,
  SkipForward,
} from "lucide-react";
import { spring } from "@/design/motion";
import { api } from "@/services/api";
import { proxied } from "@/services/images";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useAuth } from "@/features/auth/useAuth";
import { Avatar } from "@/components/Avatar";
import { LikeButton } from "@/features/library/LikeButton";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";
import { useQueueStore } from "./queueStore";
import { useArtworkColor } from "./useArtworkColor";
import { useNowPlaying } from "./useNowPlaying";
import Progress from "./Progress";

function fmt(ms: number | null): string {
  if (!ms) return "";
  const s = Math.round(ms / 1000);
  return `${Math.floor(s / 60)}:${(s % 60).toString().padStart(2, "0")}`;
}

const TABS = ["Up Next", "Lyrics", "Related", "Credits"] as const;

export default function NowPlaying() {
  const { open, setOpen } = useNowPlaying();
  const status = usePlayerStore((s) => s.status);
  const queue = useQueueStore((s) => s.queue);
  const index = useQueueStore((s) => s.index);
  const current = index >= 0 ? queue[index] : null;
  const shuffle = useQueueStore((s) => s.shuffle);
  const repeat = useQueueStore((s) => s.repeat);
  const isDesktop = useMediaQuery("(min-width: 768px)");
  const [tab, setTab] = useState<(typeof TABS)[number]>("Up Next");
  const { user } = useAuth();
  const displayName = user?.display_name ?? user?.username ?? "You";

  const toggleFullscreen = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void document.documentElement.requestFullscreen?.();
  };

  const bindSheet = useDrag(
    ({ last, movement: [, my], velocity: [, vy], direction: [, dy] }) => {
      if (last && dy > 0 && (my > window.innerHeight * 0.35 || vy > 0.6)) setOpen(false);
    },
    { axis: "y", from: () => [0, 0], filterTaps: true, enabled: !isDesktop },
  );
  const bindArt = useDrag(
    ({ swipe: [sx] }) => {
      if (sx === -1) void controller.next();
      else if (sx === 1) void controller.prev();
    },
    { axis: "x", filterTaps: true, enabled: !isDesktop },
  );

  const playing = status === "playing" || status === "buffering";
  const RepeatIcon = repeat === "one" ? Repeat1 : Repeat;

  const likedQuery = useQuery({
    queryKey: ["track", current?.trackId],
    queryFn: () => api<{ liked: boolean }>(`/tracks/${current!.trackId}`),
    enabled: !!current && open,
    staleTime: 30_000,
  });

  const tintRgb = useArtworkColor(proxied(current?.thumbnail, 128));
  const tint = tintRgb ? `${tintRgb[0]},${tintRgb[1]},${tintRgb[2]}` : null;
  const tintBg = tint
    ? `radial-gradient(120% 80% at 50% 0%, rgba(${tint},0.5) 0%, rgba(${tint},0.14) 34%, var(--bg) 72%)`
    : undefined;

  const Transport = ({ big = false }: { big?: boolean }) => (
    <div className="flex items-center justify-between">
      <button
        onClick={() => useQueueStore.getState().toggleShuffle()}
        aria-label="Shuffle"
        className={shuffle ? "text-accent" : "text-text-secondary transition-colors hover:text-text"}
      >
        <Shuffle size={22} />
      </button>
      <button onClick={() => void controller.prev()} aria-label="Previous" className="text-text">
        <SkipBack size={30} />
      </button>
      <button
        onClick={() => controller.togglePlay()}
        aria-label={playing ? "Pause" : "Play"}
        className={`grid place-items-center rounded-full bg-accent text-[var(--accent-contrast)] transition-transform hover:scale-105 ${big ? "size-16" : "size-16"}`}
      >
        {playing ? <Pause size={30} /> : <Play size={30} className="translate-x-0.5" />}
      </button>
      <button onClick={() => void controller.next()} aria-label="Next" className="text-text">
        <SkipForward size={30} />
      </button>
      <button
        onClick={() => useQueueStore.getState().cycleRepeat()}
        aria-label="Repeat"
        className={repeat !== "off" ? "text-accent" : "text-text-secondary transition-colors hover:text-text"}
      >
        <RepeatIcon size={22} />
      </button>
    </div>
  );

  const UpNext = () => (
    <ul className="flex flex-col gap-1">
      {queue.map((item, i) => {
        const isCurrent = i === index;
        return (
          <li key={item.uid}>
            <button
              onClick={() => void controller.jumpTo(item.uid)}
              className={`group flex w-full items-center gap-3 rounded-row px-2 py-2 text-left transition-colors hover:bg-surface-2 ${
                isCurrent ? "bg-surface-2" : ""
              }`}
            >
              <span className="grid w-5 shrink-0 place-items-center text-xs tabular-nums text-text-tertiary">
                {isCurrent && playing ? (
                  <span className="flex h-3.5 items-end gap-[2px]">
                    <span className="eq-bar h-full" style={{ animationDelay: "0ms", animationDuration: "0.8s" }} />
                    <span className="eq-bar h-full" style={{ animationDelay: "180ms", animationDuration: "1.05s" }} />
                    <span className="eq-bar h-full" style={{ animationDelay: "90ms", animationDuration: "0.72s" }} />
                  </span>
                ) : (
                  i + 1
                )}
              </span>
              <div className="size-10 shrink-0 overflow-hidden rounded-md bg-surface-3">
                {item.thumbnail && (
                  <img
                    src={proxied(item.thumbnail, 96) ?? item.thumbnail}
                    alt=""
                    className="size-full object-cover"
                  />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className={`truncate text-sm font-medium ${isCurrent ? "text-accent" : "text-text"}`}>
                  {item.title}
                </p>
                <p className="truncate text-xs text-text-secondary">{item.artists.join(", ")}</p>
              </div>
              <span className="shrink-0 text-xs tabular-nums text-text-tertiary">
                {fmt(item.durationMs)}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );

  return (
    <AnimatePresence>
      {open && current && (
        <motion.div
          initial={{ y: isDesktop ? 0 : "100%", opacity: isDesktop ? 0 : 1 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: isDesktop ? 0 : "100%", opacity: isDesktop ? 0 : 1 }}
          transition={spring.sheet}
          className="absolute inset-0 z-[45] flex flex-col bg-bg"
          style={{
            paddingTop: "var(--safe-top)",
            paddingBottom: "var(--safe-bottom)",
            backgroundImage: tintBg,
          }}
        >
          {isDesktop ? (
            /* ---------- Desktop: Dribbble-style player panel ---------- */
            <div className="flex min-h-0 flex-1 p-4">
              <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-3xl border border-hairline bg-surface-1/40 backdrop-blur-xl">
                {/* Panel top bar */}
                <div className="flex items-center justify-between px-6 py-4">
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setOpen(false)}
                      className="flex items-center gap-1.5 rounded-full bg-surface-2/80 px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:text-text"
                    >
                      <ChevronDown size={16} /> Minimize
                    </button>
                    <button
                      onClick={toggleFullscreen}
                      className="flex items-center gap-1.5 rounded-full bg-surface-2/80 px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:text-text"
                    >
                      <Maximize2 size={13} /> Full Screen
                    </button>
                  </div>
                  <div className="flex items-center gap-3">
                    <AudioLines size={18} className="text-accent" />
                    <Avatar name={displayName} size={32} />
                  </div>
                </div>

                {/* Body: art + queue */}
                <div className="flex min-h-0 flex-1 gap-8 px-6">
                  <div className="flex w-[40%] max-w-[520px] flex-col pb-1">
                    <div id="np-player-slot" className="w-full flex-1 rounded-2xl bg-black shadow-2xl" />
                    <div className="mt-4 flex items-end justify-between gap-4">
                      <div className="min-w-0">
                        <h2 className="truncate text-2xl font-bold tracking-tight">{current.title}</h2>
                        <p className="mt-1 truncate text-text-secondary">{current.artists.join(", ")}</p>
                      </div>
                      <LikeButton trackId={current.trackId} liked={likedQuery.data?.liked ?? false} size={26} />
                    </div>
                  </div>

                  <div className="flex min-w-0 flex-1 flex-col">
                    <div className="mb-3 flex gap-6 border-b border-hairline">
                      {TABS.map((t) => (
                        <button
                          key={t}
                          onClick={() => setTab(t)}
                          className={`relative pb-3 text-sm font-medium transition-colors ${
                            t === tab ? "text-text" : "text-text-tertiary hover:text-text-secondary"
                          }`}
                        >
                          {t}
                          {t === tab && (
                            <motion.span
                              layoutId="np-tab"
                              className="absolute inset-x-0 -bottom-px h-0.5 rounded-full bg-accent"
                            />
                          )}
                        </button>
                      ))}
                    </div>
                    <div className="min-h-0 flex-1 overflow-y-auto pr-1">
                      {tab === "Up Next" ? (
                        <UpNext />
                      ) : (
                        <p className="py-16 text-center text-sm text-text-tertiary">{tab} coming soon.</p>
                      )}
                    </div>
                  </div>
                </div>

                {/* Bottom transport bar */}
                <div className="flex flex-col items-center gap-3 px-6 pb-5 pt-4">
                  <div className="w-full max-w-xl">
                    <Progress />
                  </div>
                  <div className="w-full max-w-sm">
                    <Transport big />
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* ---------- Mobile: stacked ---------- */
            <>
              <div
                {...bindSheet()}
                className="flex touch-none items-center justify-between px-5 py-4"
              >
                <button
                  onClick={() => setOpen(false)}
                  aria-label="Close"
                  className="grid size-9 place-items-center rounded-full text-text-secondary transition-colors hover:bg-surface-2 hover:text-text"
                >
                  <ChevronDown size={24} />
                </button>
                <span className="text-xs font-semibold uppercase tracking-widest text-text-tertiary">
                  Now Playing
                </span>
                <span className="w-9" />
              </div>
              <div
                {...bindArt()}
                className="mx-auto mt-2 aspect-square w-[min(86vw,420px)] shrink-0 touch-pan-y rounded-2xl"
                aria-hidden
              />
              <div className="mx-auto mt-auto w-full max-w-md px-6 pb-6">
                <div className="flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="truncate text-xl font-bold">{current.title}</h2>
                    <p className="mt-1 truncate text-text-secondary">{current.artists.join(", ")}</p>
                  </div>
                  <LikeButton trackId={current.trackId} liked={likedQuery.data?.liked ?? false} size={24} />
                </div>
                <div className="mt-5">
                  <Progress />
                </div>
                <div className="mt-4">
                  <Transport />
                </div>
              </div>
            </>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
