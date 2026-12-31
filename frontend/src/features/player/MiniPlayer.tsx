import { useDrag } from "@use-gesture/react";
import { motion } from "motion/react";
import { Pause, Play, SkipForward } from "lucide-react";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";
import { useQueueStore } from "./queueStore";

/** Compact player bar above the tab bar. Tap opens Now Playing; swipe = prev/next. */
export default function MiniPlayer() {
  const status = usePlayerStore((s) => s.status);
  const open = usePlayerStore((s) => s.nowPlayingOpen);
  const setOpen = usePlayerStore((s) => s.setNowPlayingOpen);
  const current = useQueueStore((s) => (s.index >= 0 ? s.queue[s.index] : null));

  const bind = useDrag(
    ({ swipe: [sx] }) => {
      if (sx === -1) void controller.next();
      else if (sx === 1) void controller.prev();
    },
    { axis: "x", filterTaps: true },
  );

  if (status === "idle" || !current || open) return null;
  const playing = status === "playing" || status === "buffering";

  return (
    <motion.div
      initial={{ y: 60, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      className="fixed inset-x-0 bottom-[calc(var(--safe-bottom)+56px)] z-30 mx-auto max-w-2xl px-3"
    >
      <div
        {...bind()}
        className="flex touch-pan-y items-center gap-3 rounded-card border border-hairline bg-surface-2/90 p-2 backdrop-blur"
      >
        <button
          onClick={() => setOpen(true)}
          className="flex min-w-0 flex-1 items-center gap-3 text-left"
          aria-label="Open now playing"
        >
          <div className="size-11 shrink-0 overflow-hidden rounded-md bg-surface-3">
            {current.thumbnail && (
              <img src={current.thumbnail} alt="" className="size-full object-cover" />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-text">{current.title}</p>
            <p className="truncate text-xs text-text-secondary">{current.artists.join(", ")}</p>
          </div>
        </button>
        <button
          onClick={() => controller.togglePlay()}
          aria-label={playing ? "Pause" : "Play"}
          className="grid size-10 place-items-center rounded-full text-text"
        >
          {playing ? <Pause size={22} /> : <Play size={22} />}
        </button>
        <button
          onClick={() => void controller.next()}
          aria-label="Next"
          className="grid size-10 place-items-center text-text-secondary"
        >
          <SkipForward size={20} />
        </button>
      </div>
    </motion.div>
  );
}
