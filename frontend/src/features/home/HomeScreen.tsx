import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { Music, Play, Shuffle } from "lucide-react";
import { SiteFooter } from "@/components/SiteFooter";
import { spring } from "@/design/motion";
import { proxied } from "@/services/images";
import { Skeleton } from "@/components/Skeleton";
import { useAuth } from "@/features/auth/useAuth";
import { greeting } from "@/features/shell/greeting";
import { controller, toQueueItem } from "@/features/player/controller";
import { homeApi } from "@/features/home/api";
import type { SearchResultItem } from "@/features/search/api";

type Track = SearchResultItem & { liked?: boolean };

export default function HomeScreen() {
  const { user } = useAuth();
  const name = user?.display_name ?? user?.username ?? "";
  const { data, isLoading, isError } = useQuery({
    queryKey: ["home"],
    queryFn: homeApi.get,
  });
  const shelves = data?.shelves ?? [];

  function playFrom(list: Track[], index: number, shuffle = false) {
    const q = list
      .map((t) => toQueueItem(t))
      .filter((x): x is NonNullable<typeof x> => x !== null);
    if (!q.length) return;
    if (shuffle) enableShuffle();
    controller.playQueue(q, index, "home");
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="hidden md:block">
        <p className="text-sm text-text-secondary">{greeting()},</p>
        <h1 className="text-3xl font-bold tracking-tight">{name}</h1>
      </div>

      {isLoading && <ShelfSkeleton count={3} />}

      {isError && (
        <p className="py-16 text-center text-sm text-text-tertiary">
          Couldn&apos;t load your Home right now. Pull to refresh.
        </p>
      )}

      {!isLoading && !isError && (
        <>
          {shelves.map((shelf, s) => (
            <Shelf
              key={shelf.key}
              title={shelf.title}
              action={
                s === 0 ? (
                  <button
                    onClick={() => playFrom(shelf.tracks, 0, true)}
                    className="flex items-center gap-1.5 rounded-full bg-surface-2 px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:text-text"
                  >
                    <Shuffle size={14} /> Shuffle
                  </button>
                ) : undefined
              }
              items={shelf.tracks}
              onPlay={(i) => playFrom(shelf.tracks, i)}
            />
          ))}
          {shelves.length === 0 && (
            <p className="py-16 text-center text-sm text-text-tertiary">
              Play something from Search to start building your library.
            </p>
          )}
        </>
      )}

      <SiteFooter className="mt-4 pb-4" />
    </div>
  );
}

function enableShuffle() {
  // Enable shuffle before the queue plays (lazy import avoids a cycle).
  void import("@/features/player/queueStore").then(({ useQueueStore }) => {
    if (!useQueueStore.getState().shuffle) useQueueStore.getState().toggleShuffle();
  });
}

/** Card artwork with a graceful fallback to a song icon when the image is
 * missing or fails to load (keeps the responsive sizing + hover zoom). */
function CardArt({ src }: { src?: string | null }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);
  const resolved = src ? (proxied(src, 320) ?? src) : null;
  if (!resolved || failed) {
    return (
      <div className="grid size-full place-items-center text-text-tertiary">
        <Music size={40} />
      </div>
    );
  }
  return (
    <img
      src={resolved}
      alt=""
      onError={() => setFailed(true)}
      className="size-full object-cover transition-transform duration-500 group-hover:scale-110"
    />
  );
}

function Shelf({
  title,
  items,
  onPlay,
  action,
}: {
  title: string;
  items: Track[];
  onPlay: (index: number) => void;
  action?: React.ReactNode;
}) {
  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-xl font-bold tracking-tight">{title}</h2>
        {action}
      </div>
      <div className="-mx-4 flex items-start gap-4 overflow-x-auto px-4 pb-2 md:mx-0 md:px-0">
        {items.map((t, i) => (
          <motion.button
            key={t.id}
            onClick={() => onPlay(i)}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ ...spring.smooth, delay: Math.min(i, 10) * 0.04 }}
            className="group flex w-36 shrink-0 flex-col rounded-2xl p-3 text-left transition-colors hover:bg-surface-1/80 md:w-44"
          >
            <div className="relative h-[120px] w-[120px] overflow-hidden rounded-xl bg-surface-2 shadow-lg shadow-black/30 md:h-[152px] md:w-[152px]">
              <CardArt src={t.thumbnail} />
              <span className="absolute bottom-2 right-2 grid size-11 translate-y-2 place-items-center rounded-full bg-accent text-[var(--accent-contrast)] opacity-0 shadow-xl shadow-black/40 transition-all duration-200 group-hover:translate-y-0 group-hover:opacity-100">
                <Play size={18} className="translate-x-0.5" fill="currentColor" />
              </span>
            </div>
            <p className="mt-3 w-full truncate text-sm font-semibold">{t.title ?? "Unknown"}</p>
            <p className="w-full truncate text-xs text-text-secondary">
              {(t.artists ?? []).join(", ")}
            </p>
          </motion.button>
        ))}
      </div>
    </section>
  );
}

function ShelfSkeleton({ count }: { count: number }) {
  return (
    <div className="flex flex-col gap-8">
      {Array.from({ length: count }).map((_, s) => (
        <section key={s}>
          <Skeleton className="mb-4 h-6 w-40 rounded-md" />
          <div className="-mx-4 flex gap-4 px-4 md:mx-0 md:px-0">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="w-36 shrink-0 p-3 md:w-44">
                <Skeleton className="h-[120px] w-[120px] rounded-xl md:h-[152px] md:w-[152px]" />
                <Skeleton className="mt-3 h-4 w-28 rounded" />
                <Skeleton className="mt-1.5 h-3 w-20 rounded" />
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
