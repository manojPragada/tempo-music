import { useQuery } from "@tanstack/react-query";
import { Heart, Play } from "lucide-react";
import { Thumb } from "@/components/Thumb";
import { TrackRowSkeleton } from "@/components/Skeleton";
import { controller, toQueueItem } from "@/features/player/controller";
import { LikeButton } from "./LikeButton";
import { libraryApi } from "./api";

export default function LikedScreen() {
  const { data, isLoading } = useQuery({ queryKey: ["library"], queryFn: libraryApi.get });
  const liked = data?.liked ?? [];

  function play(index = 0) {
    const q = liked
      .map((t) => toQueueItem(t))
      .filter((x): x is NonNullable<typeof x> => x !== null);
    if (q.length) controller.playQueue(q, index, "liked");
  }

  return (
    <div className="flex flex-col gap-6">
      <header className="flex items-end gap-5">
        <div className="grid size-28 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500 shadow-lg md:size-40">
          <Heart size={56} className="fill-white text-white" />
        </div>
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-text-tertiary">Playlist</p>
          <h1 className="text-3xl font-bold tracking-tight md:text-5xl">Liked Songs</h1>
          <p className="mt-2 text-sm text-text-secondary">{liked.length} songs</p>
        </div>
      </header>

      {liked.length > 0 && (
        <button
          onClick={() => play(0)}
          className="flex w-fit items-center gap-2 rounded-full bg-accent px-6 py-3 font-semibold text-[var(--accent-contrast)] transition-transform hover:scale-105"
        >
          <Play size={20} className="translate-x-0.5" /> Play
        </button>
      )}

      {isLoading && (
        <div className="flex flex-col">
          {Array.from({ length: 8 }).map((_, i) => (
            <TrackRowSkeleton key={i} />
          ))}
        </div>
      )}
      {!isLoading && liked.length === 0 && (
        <p className="py-10 text-center text-sm text-text-tertiary">No liked songs yet.</p>
      )}

      <ul className="flex flex-col">
        {liked.map((t, i) => (
          <li key={t.id} className="group flex items-center gap-3 rounded-row px-2 py-2 hover:bg-surface-2">
            <span className="w-5 shrink-0 text-center text-sm tabular-nums text-text-tertiary">{i + 1}</span>
            <button onClick={() => play(i)} className="flex min-w-0 flex-1 items-center gap-3 text-left">
              <Thumb src={t.thumbnail} kind="track" size={40} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{t.title ?? "Unknown"}</p>
                <p className="truncate text-xs text-text-secondary">{(t.artists ?? []).join(", ")}</p>
              </div>
            </button>
            <LikeButton trackId={t.id} liked />
          </li>
        ))}
      </ul>
    </div>
  );
}
