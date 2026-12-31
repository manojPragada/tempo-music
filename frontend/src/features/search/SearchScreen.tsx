import { useEffect, useRef, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Disc3, Music2, Search, User, X } from "lucide-react";
import { dur, ease, stagger } from "@/design/motion";
import { ApiException } from "@/services/api";
import { TrackRowSkeleton } from "@/components/Skeleton";
import { controller, toQueueItem } from "@/features/player/controller";
import { search, type SearchFilter, type SearchResultItem } from "./api";

function playFromResults(items: SearchResultItem[], clicked: SearchResultItem): void {
  const tracks = items.filter((r) => r.type === "track" && r.video_id);
  const queue = tracks.map(toQueueItem).filter((q): q is NonNullable<typeof q> => q !== null);
  const start = tracks.findIndex((t) => t.id === clicked.id);
  if (queue.length) controller.playQueue(queue, Math.max(0, start), "search");
}

const FILTERS: SearchFilter[] = ["all", "songs", "albums", "artists", "playlists", "videos"];

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function formatDuration(ms?: number | null): string {
  if (!ms) return "";
  const total = Math.round(ms / 1000);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export default function SearchScreen() {
  const [raw, setRaw] = useState("");
  const [filter, setFilter] = useState<SearchFilter>("all");
  const [forceRemote, setForceRemote] = useState(false);
  const debounced = useDebounced(raw.trim(), 200);
  const inputRef = useRef<HTMLInputElement>(null);

  // Reset the remote override whenever the query or filter changes.
  useEffect(() => setForceRemote(false), [debounced, filter]);

  const query = useQuery({
    queryKey: ["search", debounced, filter, forceRemote],
    queryFn: ({ signal }) => search(debounced, filter, forceRemote, signal),
    enabled: debounced.length > 0,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  });

  const data = query.data;
  const showSkeleton = query.isFetching && !data;

  return (
    <div className="flex flex-col gap-4">
      <div className="sticky top-0 z-10 -mx-6 bg-bg/80 px-6 pb-2 pt-1 backdrop-blur">
        <div className="flex items-center gap-2 rounded-row border border-hairline bg-surface-2 px-3 focus-within:border-accent">
          <Search size={18} className="text-text-tertiary" />
          <input
            ref={inputRef}
            value={raw}
            onChange={(e) => setRaw(e.target.value)}
            placeholder="Songs, artists, albums"
            autoCapitalize="none"
            spellCheck={false}
            className="flex-1 bg-transparent py-2.5 text-text outline-none placeholder:text-text-tertiary"
          />
          {raw && (
            <button aria-label="Clear" onClick={() => setRaw("")} className="text-text-tertiary">
              <X size={18} />
            </button>
          )}
        </div>

        <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
          {FILTERS.map((f) => (
            <FilterChip key={f} label={f} active={f === filter} onClick={() => setFilter(f)} />
          ))}
        </div>
      </div>

      {debounced.length === 0 && <EmptyPrompt />}

      {debounced.length > 0 && (
        <section className="flex flex-col gap-1">
          {data && <SourceChip source={data.source} degraded={data.degraded} />}

          {showSkeleton &&
            Array.from({ length: 6 }).map((_, i) => <TrackRowSkeleton key={i} />)}

          {query.isError && !data && (
            <ErrorState message={errMessage(query.error)} onRetry={() => query.refetch()} />
          )}

          {data && data.results.length === 0 && !query.isFetching && (
            <p className="py-8 text-center text-sm text-text-tertiary">
              No results for “{debounced}”.
            </p>
          )}

          <ResultList items={data?.results ?? []} />

          {data && (data.source === "local" || data.source === "cache") && data.has_more_remote && (
            <button
              onClick={() => setForceRemote(true)}
              className="mt-2 self-center rounded-full border border-hairline px-4 py-2 text-sm text-text-secondary transition-colors hover:text-text"
            >
              Search YouTube Music
            </button>
          )}
        </section>
      )}
    </div>
  );
}

function FilterChip({
  label,
  active,
  onClick,
}: {
  label: string;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`relative shrink-0 rounded-full px-3 py-1.5 text-sm capitalize transition-colors ${
        active ? "text-[var(--accent-contrast)]" : "text-text-secondary hover:text-text"
      }`}
    >
      {active && (
        <motion.span
          layoutId="filter-active"
          className="absolute inset-0 -z-10 rounded-full bg-accent"
          transition={{ type: "spring", stiffness: 400, damping: 32 }}
        />
      )}
      {label}
    </button>
  );
}

function SourceChip({ source, degraded }: { source: string; degraded: boolean }) {
  const label =
    source === "remote" ? "From YouTube Music" : source === "cache" ? "From cache" : "From your library";
  return (
    <div className="mb-1 flex items-center gap-2 text-xs text-text-tertiary">
      <span className="rounded-full bg-surface-2 px-2 py-0.5">{label}</span>
      {degraded && <span className="text-amber-400">YouTube Music is slow — showing your library</span>}
    </div>
  );
}

function ResultList({ items }: { items: SearchResultItem[] }) {
  return (
    <ul>
      <AnimatePresence initial={false}>
        {items.map((item, i) => (
          <motion.li
            key={`${item.type}:${item.id}`}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: dur.base,
              ease: ease.out,
              delay: Math.min(i, stagger.maxItems) * stagger.list,
            }}
          >
            <ResultRow item={item} onPlay={() => playFromResults(items, item)} />
          </motion.li>
        ))}
      </AnimatePresence>
    </ul>
  );
}

function ResultRow({ item, onPlay }: { item: SearchResultItem; onPlay: () => void }) {
  const Icon = item.type === "artist" ? User : item.type === "album" ? Disc3 : Music2;
  const subtitle =
    item.type === "track"
      ? (item.artists ?? []).join(", ")
      : item.type === "album"
        ? ["Album", item.year].filter(Boolean).join(" · ")
        : "Artist";
  const isTrack = item.type === "track";
  return (
    <button
      type="button"
      onClick={isTrack ? onPlay : undefined}
      disabled={!isTrack}
      className="flex w-full items-center gap-3 rounded-row px-1 py-2 text-left transition-colors enabled:hover:bg-surface-2 disabled:cursor-default"
    >
      <div
        className={`grid size-12 shrink-0 place-items-center overflow-hidden bg-surface-3 text-text-tertiary ${
          item.type === "artist" ? "rounded-full" : "rounded-md"
        }`}
      >
        {item.thumbnail ? (
          <img
            src={item.thumbnail}
            alt=""
            loading="lazy"
            decoding="async"
            width={48}
            height={48}
            className="size-full object-cover"
          />
        ) : (
          <Icon size={20} />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-text">{item.title ?? "Unknown"}</p>
        <p className="truncate text-xs text-text-secondary">{subtitle}</p>
      </div>
      {item.type === "track" && item.duration_ms && (
        <span className="text-xs tabular-nums text-text-tertiary">
          {formatDuration(item.duration_ms)}
        </span>
      )}
    </button>
  );
}

function EmptyPrompt() {
  return (
    <div className="flex flex-col items-center gap-2 py-16 text-center text-text-tertiary">
      <Search size={28} />
      <p className="text-sm">Search for songs, artists and albums.</p>
    </div>
  );
}

function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="flex flex-col items-center gap-3 py-12 text-center">
      <p className="text-sm text-text-secondary">{message}</p>
      <button
        onClick={onRetry}
        className="rounded-full border border-hairline px-4 py-2 text-sm text-text-secondary hover:text-text"
      >
        Try again
      </button>
    </div>
  );
}

function errMessage(err: unknown): string {
  if (err instanceof ApiException) return err.error.message;
  return "Something went wrong.";
}
