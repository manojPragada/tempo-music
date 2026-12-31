import { useEffect, useState } from "react";

export type Rgb = [number, number, number];

/** Extract a vivid dominant colour from a (same-origin) artwork URL, for tinting.
 * Weights saturated pixels so the tint isn't washed-out grey. */
export function useArtworkColor(url: string | null): Rgb | null {
  const [rgb, setRgb] = useState<Rgb | null>(null);

  useEffect(() => {
    if (!url) {
      setRgb(null);
      return;
    }
    let cancelled = false;
    const img = new Image();
    img.decoding = "async";

    img.onload = () => {
      if (cancelled) return;
      const n = 16;
      const canvas = document.createElement("canvas");
      canvas.width = n;
      canvas.height = n;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      if (!ctx) return;
      ctx.drawImage(img, 0, 0, n, n);
      let data: Uint8ClampedArray;
      try {
        data = ctx.getImageData(0, 0, n, n).data;
      } catch {
        return; // tainted canvas (non-same-origin) — skip tint
      }
      let r = 0;
      let g = 0;
      let b = 0;
      let total = 0;
      for (let i = 0; i < data.length; i += 4) {
        const rr = data[i];
        const gg = data[i + 1];
        const bb = data[i + 2];
        const sat = Math.max(rr, gg, bb) - Math.min(rr, gg, bb);
        const weight = 1 + (sat / 255) * 3;
        r += rr * weight;
        g += gg * weight;
        b += bb * weight;
        total += weight;
      }
      if (total > 0) {
        setRgb([Math.round(r / total), Math.round(g / total), Math.round(b / total)]);
      }
    };
    img.onerror = () => {
      if (!cancelled) setRgb(null);
    };
    img.src = url;

    return () => {
      cancelled = true;
    };
  }, [url]);

  return rgb;
}
