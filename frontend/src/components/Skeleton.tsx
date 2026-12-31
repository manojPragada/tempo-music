import type { CSSProperties } from "react";

/** Shimmer skeleton (§13.3). Static under prefers-reduced-motion (handled in CSS). */
export function Skeleton({
  className = "",
  style,
}: {
  className?: string;
  style?: CSSProperties;
}) {
  return <div className={`tempo-shimmer rounded-row ${className}`} style={style} aria-hidden />;
}

export function TrackRowSkeleton() {
  return (
    <div className="flex items-center gap-3 px-1 py-2">
      <Skeleton className="size-12 shrink-0 rounded-md" />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <Skeleton className="h-3.5 w-1/2" />
        <Skeleton className="h-3 w-1/3" />
      </div>
    </div>
  );
}
