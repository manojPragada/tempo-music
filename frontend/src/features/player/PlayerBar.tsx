import { useDrag } from "@use-gesture/react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import {
  ChevronUp,
  Pause,
  Play,
  Repeat,
  Repeat1,
  Shuffle,
  SkipBack,
  SkipForward,
} from "lucide-react";
import { Spinner } from "@/components/Spinner";
import { api } from "@/services/api";
import { Thumb } from "@/components/Thumb";
import { LikeButton } from "@/features/library/LikeButton";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";
import { useQueueStore } from "./queueStore";
import { useNowPlaying } from "./useNowPlaying";
import Progress from "./Progress";

function fmt(sec: number): string {
  if (!isFinite(sec) || sec < 0) sec = 0;
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function MiniProgress() {
  const position = usePlayerStore((s) => s.position);
  const duration = usePlayerStore((s) => s.duration);
  const frac = duration ? Math.min(position / duration, 1) : 0;
  return (
    <div className="absolute inset-x-0 top-0 h-0.5 overflow-hidden bg-surface-3">
      <div className="h-full origin-left bg-accent" style={{ transform: `scaleX(${frac})` }} />
    </div>
  );
}

function TimeReadout() {
  const position = usePlayerStore((s) => s.position);
  const duration = usePlayerStore((s) => s.duration);
  return (
    <span className="hidden tabular-nums text-[11px] text-text-tertiary lg:block">
      {fmt(position)} / {fmt(duration)}
    </span>
  );
}

export default function PlayerBar() {
  const status = usePlayerStore((s) => s.status);
  const { open, setOpen } = useNowPlaying();
  const current = useQueueStore((s) => (s.index >= 0 ? s.queue[s.index] : null));
  const shuffle = useQueueStore((s) => s.shuffle);
  const repeat = useQueueStore((s) => s.repeat);

  const bind = useDrag(
    ({ swipe: [sx] }) => {
      if (sx === -1) void controller.next();
      else if (sx === 1) void controller.prev();
    },
    { axis: "x", filterTaps: true },
  );

  const liked = useQuery({
    queryKey: ["track", current?.trackId],
    queryFn: () => api<{ liked: boolean }>(`/tracks/${current!.trackId}`),
    enabled: !!current,
    staleTime: 30_000,
  });

  if (status === "idle" || !current || open) return null;
  const playing = status === "playing" || status === "buffering";
  const busy = status === "loading" || status === "buffering";
  const RepeatIcon = repeat === "one" ? Repeat1 : Repeat;

  const artwork = (size: number) => (
    <Thumb src={current.thumbnail} kind="track" size={size} />
  );

  return (
    <>
      {/* Mobile: compact floating card */}
      <motion.div
        initial={{ y: 40, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        className="absolute inset-x-3 bottom-[calc(var(--safe-bottom)+56px)] z-30 md:hidden"
      >
        <div
          {...bind()}
          className="relative flex touch-pan-y items-center gap-3 overflow-hidden rounded-card border border-hairline bg-surface-2/90 p-2 backdrop-blur"
        >
          <MiniProgress />
        <button
          onClick={() => setOpen(true)}
          className="flex min-w-0 flex-1 items-center gap-3 text-left"
          aria-label="Open now playing"
        >
          {artwork(44)}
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
          {busy ? <Spinner size={20} className="text-text-secondary" /> : playing ? <Pause size={22} /> : <Play size={22} />}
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

      {/* Desktop: full-width Spotify-style bar, seek bar fused to its top edge */}
      <div className="relative hidden h-20 shrink-0 items-center gap-4 border-t border-hairline bg-surface-1/95 px-6 backdrop-blur md:flex">
        {/* Seek line sitting on the top edge, draggable with a hover handle */}
        <div className="absolute inset-x-0 -top-2.5 z-10">
          <Progress bare />
        </div>

        {/* Left: clicking the song card opens Now Playing */}
        <div className="flex w-[30%] min-w-0 items-center gap-3">
          <button
            onClick={() => setOpen(true)}
            aria-label="Open now playing"
            className="flex min-w-0 items-center gap-3 text-left transition-opacity hover:opacity-90"
          >
            {artwork(56)}
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-text">{current.title}</p>
              <p className="truncate text-xs text-text-secondary">{current.artists.join(", ")}</p>
            </div>
          </button>
          <LikeButton trackId={current.trackId} liked={liked.data?.liked ?? false} size={18} />
        </div>

        {/* Center: transport */}
        <div className="flex flex-1 items-center justify-center gap-6">
          <button
            onClick={() => useQueueStore.getState().toggleShuffle()}
            aria-label="Shuffle"
            className={shuffle ? "text-accent" : "text-text-tertiary transition-colors hover:text-text"}
          >
            <Shuffle size={18} />
          </button>
          <button
            onClick={() => void controller.prev()}
            aria-label="Previous"
            className="text-text-secondary transition-colors hover:text-text"
          >
            <SkipBack size={22} />
          </button>
          <button
            onClick={() => controller.togglePlay()}
            aria-label={playing ? "Pause" : "Play"}
            className="grid size-11 place-items-center rounded-full bg-accent text-[var(--accent-contrast)] shadow-md transition-transform hover:scale-105"
          >
            {busy ? (
              <Spinner size={20} className="text-[var(--accent-contrast)]" />
            ) : playing ? (
              <Pause size={22} />
            ) : (
              <Play size={22} className="translate-x-0.5" />
            )}
          </button>
          <button
            onClick={() => void controller.next()}
            aria-label="Next"
            className="text-text-secondary transition-colors hover:text-text"
          >
            <SkipForward size={22} />
          </button>
          <button
            onClick={() => useQueueStore.getState().cycleRepeat()}
            aria-label="Repeat"
            className={repeat !== "off" ? "text-accent" : "text-text-tertiary transition-colors hover:text-text"}
          >
            <RepeatIcon size={18} />
          </button>
        </div>

        {/* Right: time + expand */}
        <div className="flex w-[30%] items-center justify-end gap-4">
          <TimeReadout />
          <button
            onClick={() => setOpen(true)}
            aria-label="Open now playing"
            className="grid size-9 place-items-center rounded-row text-text-tertiary transition-colors hover:text-text"
          >
            <ChevronUp size={20} />
          </button>
        </div>
      </div>
    </>
  );
}
