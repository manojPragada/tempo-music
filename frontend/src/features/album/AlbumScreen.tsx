import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { Play } from "lucide-react";
import { Thumb } from "@/components/Thumb";
import { controller, toQueueItem } from "@/features/player/controller";
import { catalogApi } from "@/features/library/api";

export default function AlbumScreen() {
  const { id = "" } = useParams();
  const { data, isLoading } = useQuery({
    queryKey: ["album", id],
    queryFn: () => catalogApi.getAlbum(id),
    enabled: !!id,
  });

  function play(index = 0) {
    const q = (data?.tracks ?? [])
      .map((t) => toQueueItem(t))
      .filter((x): x is NonNullable<typeof x> => x !== null);
    if (q.length) controller.playQueue(q, index, "album");
  }

  if (isLoading) return <p className="text-sm text-text-tertiary">Loading…</p>;
  if (!data) return <p className="py-10 text-center text-text-tertiary">Album not found.</p>;

  const meta = ["Album", data.year, `${data.tracks.length} songs`].filter(Boolean).join(" · ");

  return (
    <div className="flex flex-col gap-6">
      <header className="flex items-end gap-5">
        <Thumb src={data.artwork} kind="album" size={160} rounded="rounded-xl" className="shadow-lg" />
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-text-tertiary">Album</p>
          <h1 className="text-3xl font-bold tracking-tight md:text-5xl">{data.title ?? "Unknown"}</h1>
          <p className="mt-2 text-sm text-text-secondary">
            {data.artists.join(", ")}
            {data.artists.length ? " · " : ""}
            {meta}
          </p>
        </div>
      </header>

      {data.tracks.length > 0 && (
        <button
          onClick={() => play(0)}
          className="flex w-fit items-center gap-2 rounded-full bg-accent px-6 py-3 font-semibold text-[var(--accent-contrast)] transition-transform hover:scale-105"
        >
          <Play size={20} className="translate-x-0.5" /> Play
        </button>
      )}

      <ul className="flex flex-col">
        {data.tracks.map((t, i) => (
          <li key={t.id}>
            <button
              onClick={() => play(i)}
              className="flex w-full items-center gap-3 rounded-row px-2 py-2 text-left transition-colors hover:bg-surface-2"
            >
              <span className="w-5 shrink-0 text-center text-sm tabular-nums text-text-tertiary">{i + 1}</span>
              <Thumb src={t.thumbnail} kind="track" size={40} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{t.title ?? "Unknown"}</p>
                <p className="truncate text-xs text-text-secondary">{(t.artists ?? []).join(", ")}</p>
              </div>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
