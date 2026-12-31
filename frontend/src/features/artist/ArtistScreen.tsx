import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router";
import { Play } from "lucide-react";
import { Thumb } from "@/components/Thumb";
import { controller, toQueueItem } from "@/features/player/controller";
import { catalogApi, libraryApi } from "@/features/library/api";

export default function ArtistScreen() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["artist", id],
    queryFn: () => catalogApi.getArtist(id),
    enabled: !!id,
  });

  const follow = useMutation({
    mutationFn: () =>
      data?.following ? libraryApi.unfollow(id) : libraryApi.follow(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["artist", id] });
      void qc.invalidateQueries({ queryKey: ["library"] });
    },
  });

  function play(index = 0) {
    const q = (data?.tracks ?? [])
      .map((t) => toQueueItem(t))
      .filter((x): x is NonNullable<typeof x> => x !== null);
    if (q.length) controller.playQueue(q, index, "artist");
  }

  if (isLoading) return <p className="text-sm text-text-tertiary">Loading…</p>;
  if (!data) return <p className="py-10 text-center text-text-tertiary">Artist not found.</p>;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex items-end gap-5">
        <Thumb src={data.image} kind="artist" size={160} className="shadow-lg" />
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-text-tertiary">Artist</p>
          <h1 className="text-3xl font-bold tracking-tight md:text-5xl">{data.name ?? "Unknown"}</h1>
          {data.tags.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {data.tags.map((t) => (
                <span key={t} className="rounded-full bg-surface-2 px-2.5 py-0.5 text-xs capitalize text-text-secondary">
                  {t}
                </span>
              ))}
            </div>
          )}
        </div>
      </header>

      <div className="flex items-center gap-3">
        {data.tracks.length > 0 && (
          <button
            onClick={() => play(0)}
            className="flex items-center gap-2 rounded-full bg-accent px-6 py-3 font-semibold text-[var(--accent-contrast)] transition-transform hover:scale-105"
          >
            <Play size={20} className="translate-x-0.5" /> Play
          </button>
        )}
        <button
          onClick={() => follow.mutate()}
          className={`rounded-full border px-5 py-2.5 text-sm font-semibold transition-colors ${
            data.following
              ? "border-accent text-accent"
              : "border-hairline text-text-secondary hover:text-text"
          }`}
        >
          {data.following ? "Following" : "Follow"}
        </button>
      </div>

      <section>
        <h2 className="mb-2 text-lg font-bold">Songs</h2>
        {data.tracks.length === 0 && (
          <p className="py-6 text-sm text-text-tertiary">No songs in your library yet.</p>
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
      </section>
    </div>
  );
}
