import { useEffect, useState } from "react";
import { Disc3, Music, User } from "lucide-react";
import { proxied } from "@/services/images";

export type ThumbKind = "track" | "artist" | "album";

const ICONS = { track: Music, artist: User, album: Disc3 };

/**
 * Artwork with a graceful fallback: when the image is missing or fails to load,
 * a type-appropriate icon (song / artist / album) is shown instead of a broken
 * image. Artists render as a circle.
 */
export function Thumb({
  src,
  alt = "",
  kind = "track",
  size,
  className = "",
  rounded,
}: {
  src?: string | null;
  alt?: string;
  kind?: ThumbKind;
  size: number;
  className?: string;
  rounded?: string;
}) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);

  const Icon = ICONS[kind];
  const shape = rounded ?? (kind === "artist" ? "rounded-full" : "rounded-md");
  const resolved = src ? (proxied(src, size * 2) ?? src) : null;

  return (
    <div
      className={`grid shrink-0 place-items-center overflow-hidden bg-surface-3 text-text-tertiary ${shape} ${className}`}
      style={{ width: size, height: size }}
    >
      {resolved && !failed ? (
        <img
          src={resolved}
          alt={alt}
          loading="lazy"
          className="size-full object-cover"
          onError={() => setFailed(true)}
        />
      ) : (
        <Icon size={Math.round(size * 0.42)} />
      )}
    </div>
  );
}
