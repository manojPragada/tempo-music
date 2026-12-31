import { api } from "@/services/api";
import type { SearchResultItem } from "@/features/search/api";

export interface HomeShelf {
  key: string;
  title: string;
  tracks: SearchResultItem[];
}

export interface HomeData {
  shelves: HomeShelf[];
}

export const homeApi = {
  get: () => api<HomeData>("/home"),
};

export type FeedbackKind = "not_interested" | "like" | "dislike";

export const recsApi = {
  upNext: (seed?: string) =>
    api<{ tracks: SearchResultItem[] }>(
      seed ? `/recs/up-next?seed=${encodeURIComponent(seed)}` : "/recs/up-next",
    ),
  feedback: (trackId: string, kind: FeedbackKind) =>
    api<{ ok: boolean }>("/recs/feedback", {
      method: "POST",
      body: JSON.stringify({ track_id: trackId, kind }),
    }),
};
