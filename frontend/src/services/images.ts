/** Route remote artwork through the same-origin /img resize proxy (§Phase 5).
 * Same-origin means a <canvas> can read it for dominant-color extraction. */
export function proxied(url: string | null | undefined, w: number): string | null {
  if (!url) return null;
  if (url.startsWith("/") || url.startsWith("data:") || url.startsWith("blob:")) return url;
  return `/api/img?url=${encodeURIComponent(url)}&w=${w}`;
}
