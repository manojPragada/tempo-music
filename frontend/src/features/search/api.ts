import { api } from "@/services/api";

export type SearchFilter = "all" | "songs" | "albums" | "artists" | "playlists" | "videos";

export interface SearchResultItem {
  type: "track" | "album" | "artist";
  id: string;
  title: string | null;
  artists?: string[];
  duration_ms?: number | null;
  thumbnail?: string | null;
  video_id?: string | null;
  year?: number | null;
  explicit?: boolean;
}

export interface SearchResponse {
  source: "cache" | "local" | "remote";
  degraded: boolean;
  has_more_remote: boolean;
  results: SearchResultItem[];
}

export interface Suggestion {
  text: string;
  kind: "recent" | "entity";
}

export function search(
  q: string,
  filter: SearchFilter,
  remote: boolean,
  signal?: AbortSignal,
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q, filter, remote: String(remote) });
  return api<SearchResponse>(`/search?${params}`, { signal });
}

export function suggest(q: string, signal?: AbortSignal): Promise<Suggestion[]> {
  return api<Suggestion[]>(`/search/suggest?q=${encodeURIComponent(q)}`, { signal });
}
