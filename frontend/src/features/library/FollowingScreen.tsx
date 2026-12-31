import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { Thumb } from "@/components/Thumb";
import { libraryApi } from "./api";

export default function FollowingScreen() {
  const navigate = useNavigate();
  const { data, isLoading } = useQuery({ queryKey: ["library"], queryFn: libraryApi.get });
  const artists = data?.artists ?? [];

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-3xl font-bold tracking-tight">Following</h1>

      {isLoading && <p className="text-sm text-text-tertiary">Loading…</p>}
      {!isLoading && artists.length === 0 && (
        <p className="py-10 text-center text-sm text-text-tertiary">
          You're not following any artists yet.
        </p>
      )}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
        {artists.map((a) => (
          <button
            key={a.id}
            onClick={() => navigate(`/artist/${a.id}`)}
            className="flex flex-col items-center gap-3 rounded-xl p-4 text-center transition-colors hover:bg-surface-2"
          >
            <Thumb src={a.thumbnail} kind="artist" size={128} />
            <p className="w-full truncate text-sm font-medium">{a.name ?? "Unknown"}</p>
          </button>
        ))}
      </div>
    </div>
  );
}
