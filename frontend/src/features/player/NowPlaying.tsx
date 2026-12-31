import { useDrag } from "@use-gesture/react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, Pause, Play, Repeat, Repeat1, Shuffle, SkipBack, SkipForward } from "lucide-react";
import { spring } from "@/design/motion";
import { api } from "@/services/api";
import { proxied } from "@/services/images";
import { LikeButton } from "@/features/library/LikeButton";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";
import { useQueueStore } from "./queueStore";
import { useArtworkColor } from "./useArtworkColor";
import Progress from "./Progress";

export default function NowPlaying() {
  const open = usePlayerStore((s) => s.nowPlayingOpen);
  const setOpen = usePlayerStore((s) => s.setNowPlayingOpen);
  const status = usePlayerStore((s) => s.status);
  const current = useQueueStore((s) => (s.index >= 0 ? s.queue[s.index] : null));
  const shuffle = useQueueStore((s) => s.shuffle);
  const repeat = useQueueStore((s) => s.repeat);

  // Swipe down to dismiss (velocity-aware), swipe artwork area left/right = next/prev.
  const bindSheet = useDrag(
    ({ last, movement: [, my], velocity: [, vy], direction: [, dy] }) => {
      if (last && dy > 0 && (my > window.innerHeight * 0.35 || vy > 0.6)) setOpen(false);
    },
    { axis: "y", from: () => [0, 0], filterTaps: true },
  );

  const bindArt = useDrag(
    ({ swipe: [sx] }) => {
      if (sx === -1) void controller.next();
      else if (sx === 1) void controller.prev();
    },
    { axis: "x", filterTaps: true },
  );

  const playing = status === "playing" || status === "buffering";
  const RepeatIcon = repeat === "one" ? Repeat1 : Repeat;

  const likedQuery = useQuery({
    queryKey: ["track", current?.trackId],
    queryFn: () => api<{ liked: boolean }>(`/tracks/${current!.trackId}`),
    enabled: !!current && open,
    staleTime: 30_000,
  });

  const tint = useArtworkColor(proxied(current?.thumbnail, 128));
  const tintBg = tint
    ? `linear-gradient(180deg, rgba(${tint[0]},${tint[1]},${tint[2]},0.55) 0%, `
      + `rgba(${tint[0]},${tint[1]},${tint[2]},0.12) 38%, var(--bg) 70%)`
    : undefined;

  return (
    <AnimatePresence>
      {open && current && (
        <motion.div
          initial={{ y: "100%" }}
          animate={{ y: 0 }}
          exit={{ y: "100%" }}
          transition={spring.sheet}
          className="fixed inset-0 z-[45] flex flex-col bg-bg"
          style={{
            paddingTop: "var(--safe-top)",
            paddingBottom: "var(--safe-bottom)",
            backgroundImage: tintBg,
          }}
        >
          <div {...bindSheet()} className="flex touch-none items-center justify-between px-5 py-3">
            <button onClick={() => setOpen(false)} aria-label="Close" className="text-text-secondary">
              <ChevronDown size={26} />
            </button>
            <span className="text-xs font-medium uppercase tracking-wide text-text-tertiary">
              Now Playing
            </span>
            <span className="w-6" />
          </div>

          {/* The PlayerHost iframe is positioned over this square by CSS; keep the
              space reserved so nothing overlaps the player. */}
          <div
            {...bindArt()}
            className="mx-auto mt-2 aspect-square w-[min(88vw,440px)] shrink-0 touch-pan-y rounded-card"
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

            <div className="mt-4 flex items-center justify-between">
              <button
                onClick={() => useQueueStore.getState().toggleShuffle()}
                aria-label="Shuffle"
                className={shuffle ? "text-accent" : "text-text-secondary"}
              >
                <Shuffle size={22} />
              </button>
              <button onClick={() => void controller.prev()} aria-label="Previous" className="text-text">
                <SkipBack size={30} />
              </button>
              <button
                onClick={() => controller.togglePlay()}
                aria-label={playing ? "Pause" : "Play"}
                className="grid size-16 place-items-center rounded-full bg-accent text-[var(--accent-contrast)]"
              >
                {playing ? <Pause size={30} /> : <Play size={30} className="translate-x-0.5" />}
              </button>
              <button onClick={() => void controller.next()} aria-label="Next" className="text-text">
                <SkipForward size={30} />
              </button>
              <button
                onClick={() => useQueueStore.getState().cycleRepeat()}
                aria-label="Repeat"
                className={repeat !== "off" ? "text-accent" : "text-text-secondary"}
              >
                <RepeatIcon size={22} />
              </button>
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
