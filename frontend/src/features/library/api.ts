import { api } from "@/services/api";
import type { SearchResultItem } from "@/features/search/api";

export interface PlaylistSummary {
  id: string;
  name: string;
  description: string | null;
  kind: string;
  pinned: boolean;
  track_count: number;
  updated_at: number;
}

export interface PlaylistItem {
  item_id: string;
  position: string;
  track: SearchResultItem & { liked?: boolean };
}

export interface PlaylistDetail extends PlaylistSummary {
  items: PlaylistItem[];
}

export interface ArtistBrief {
  id: string;
  name: string | null;
  thumbnail: string | null;
}

export interface LibraryData {
  liked: (SearchResultItem & { liked?: boolean })[];
  artists: ArtistBrief[];
  recent: SearchResultItem[];
}

export const libraryApi = {
  get: () => api<LibraryData>("/library"),
  listPlaylists: () => api<PlaylistSummary[]>("/playlists"),
  getPlaylist: (id: string) => api<PlaylistDetail>(`/playlists/${id}`),
  createPlaylist: (name: string) =>
    api<PlaylistSummary>("/playlists", { method: "POST", body: JSON.stringify({ name }) }),
  deletePlaylist: (id: string) => api<void>(`/playlists/${id}`, { method: "DELETE" }),
  addItems: (id: string, trackIds: string[]) =>
    api<PlaylistItem[]>(`/playlists/${id}/items`, {
      method: "POST",
      body: JSON.stringify({ track_ids: trackIds }),
    }),
  moveItem: (id: string, itemId: string, afterId: string | null) =>
    api<PlaylistItem>(`/playlists/${id}/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ after_id: afterId }),
    }),
  removeItem: (id: string, itemId: string) =>
    api<void>(`/playlists/${id}/items/${itemId}`, { method: "DELETE" }),
  setRating: (trackId: string, value: number) =>
    api<void>(`/ratings/${trackId}`, { method: "PUT", body: JSON.stringify({ value }) }),
  clearRating: (trackId: string) => api<void>(`/ratings/${trackId}`, { method: "DELETE" }),
  follow: (artistId: string) => api<void>(`/follows/${artistId}`, { method: "PUT" }),
  unfollow: (artistId: string) => api<void>(`/follows/${artistId}`, { method: "DELETE" }),
};

export interface ArtistDetail {
  id: string;
  name: string | null;
  image: string | null;
  following: boolean;
  tags: string[];
  tracks: SearchResultItem[];
}

export interface AlbumDetail {
  id: string;
  title: string | null;
  artists: string[];
  year: number | null;
  artwork: string | null;
  tracks: SearchResultItem[];
}

export const catalogApi = {
  getArtist: (id: string) => api<ArtistDetail>(`/artists/${id}`),
  getAlbum: (id: string) => api<AlbumDetail>(`/albums/${id}`),
};
