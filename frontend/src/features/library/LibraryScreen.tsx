import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ListMusic, Plus } from "lucide-react";
import { controller, toQueueItem } from "@/features/player/controller";
import { LikeButton } from "./LikeButton";
import PlaylistScreen from "./PlaylistScreen";
import { libraryApi } from "./api";

type Tab = "playlists" | "liked" | "artists";
const TABS: Tab[] = ["playlists", "liked", "artists"];

export default function LibraryScreen() {
  const [tab, setTab] = useState<Tab>("playlists");
  const [openId, setOpenId] = useState<string | null>(null);

  if (openId) return <PlaylistScreen id={openId} onBack={() => setOpenId(null)} />;

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold tracking-tight">Library</h1>
      <div className="flex gap-2">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`rounded-full px-3 py-1.5 text-sm capitalize transition-colors ${
              t === tab ? "bg-accent text-[var(--accent-contrast)]" : "bg-surface-2 text-text-secondary"
            }`}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === "playlists" && <Playlists onOpen={setOpenId} />}
      {tab === "liked" && <Liked />}
      {tab === "artists" && <Artists />}
    </div>
  );
}

function Playlists({ onOpen }: { onOpen: (id: string) => void }) {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["playlists"],
    queryFn: libraryApi.listPlaylists,
  });
  const create = useMutation({
    mutationFn: (name: string) => libraryApi.createPlaylist(name),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["playlists"] }),
  });

  function newPlaylist() {
    const name = window.prompt("Playlist name");
    if (name?.trim()) create.mutate(name.trim());
  }

  return (
    <div className="flex flex-col gap-1">
      <button
        onClick={newPlaylist}
        className="mb-1 flex items-center gap-3 rounded-row px-1 py-2 text-left text-accent"
      >
        <span className="grid size-10 place-items-center rounded-md bg-surface-2">
          <Plus size={20} />
        </span>
        New playlist
      </button>
      {isLoading && <p className="text-sm text-text-tertiary">Loading…</p>}
      {data?.length === 0 && (
        <p className="py-8 text-center text-sm text-text-tertiary">No playlists yet.</p>
      )}
      {data?.map((p) => (
        <button
          key={p.id}
          onClick={() => onOpen(p.id)}
          className="flex items-center gap-3 rounded-row px-1 py-2 text-left hover:bg-surface-2"
        >
          <span className="grid size-10 place-items-center rounded-md bg-surface-3 text-text-tertiary">
            <ListMusic size={18} />
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">{p.name}</p>
            <p className="truncate text-xs text-text-secondary">{p.track_count} songs</p>
          </div>
        </button>
      ))}
    </div>
  );
}

function Liked() {
  const { data, isLoading } = useQuery({ queryKey: ["library"], queryFn: libraryApi.get });

  function play(index: number) {
    const q = (data?.liked ?? [])
      .map((t) => toQueueItem(t))
      .filter((x): x is NonNullable<typeof x> => x !== null);
    if (q.length) controller.playQueue(q, index, "library");
  }

  if (isLoading) return <p className="text-sm text-text-tertiary">Loading…</p>;
  if (!data?.liked.length)
    return <p className="py-8 text-center text-sm text-text-tertiary">No liked songs yet.</p>;

  return (
    <ul className="flex flex-col">
      {data.liked.map((t, i) => (
        <li key={t.id} className="flex items-center gap-3 rounded-row px-1 py-2 hover:bg-surface-2">
          <button onClick={() => play(i)} className="flex min-w-0 flex-1 items-center gap-3 text-left">
            <div className="size-10 shrink-0 overflow-hidden rounded-md bg-surface-3">
              {t.thumbnail && <img src={t.thumbnail} alt="" className="size-full object-cover" />}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{t.title ?? "Unknown"}</p>
              <p className="truncate text-xs text-text-secondary">{(t.artists ?? []).join(", ")}</p>
            </div>
          </button>
          <LikeButton trackId={t.id} liked />
        </li>
      ))}
    </ul>
  );
}

function Artists() {
  const { data, isLoading } = useQuery({ queryKey: ["library"], queryFn: libraryApi.get });
  if (isLoading) return <p className="text-sm text-text-tertiary">Loading…</p>;
  if (!data?.artists.length)
    return <p className="py-8 text-center text-sm text-text-tertiary">No followed artists yet.</p>;
  return (
    <ul className="flex flex-col">
      {data.artists.map((a) => (
        <li key={a.id} className="flex items-center gap-3 rounded-row px-1 py-2">
          <div className="size-10 shrink-0 overflow-hidden rounded-full bg-surface-3">
            {a.thumbnail && <img src={a.thumbnail} alt="" className="size-full object-cover" />}
          </div>
          <p className="truncate text-sm font-medium">{a.name}</p>
        </li>
      ))}
    </ul>
  );
}
