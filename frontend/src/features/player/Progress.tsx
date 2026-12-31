import { useEffect, useRef, useState } from "react";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";

function fmt(sec: number): string {
  if (!isFinite(sec) || sec < 0) sec = 0;
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export default function Progress({ bare = false }: { bare?: boolean }) {
  const position = usePlayerStore((s) => s.position);
  const duration = usePlayerStore((s) => s.duration);
  const status = usePlayerStore((s) => s.status);
  const buffered = usePlayerStore((s) => s.bufferedFraction);
  const barRef = useRef<HTMLDivElement>(null);
  const [dragFrac, setDragFrac] = useState<number | null>(null);
  const [display, setDisplay] = useState(position);

  // Interpolate between 250 ms polls with rAF for a smooth bar.
  useEffect(() => {
    if (status !== "playing" || dragFrac !== null) {
      setDisplay(position);
      return;
    }
    let raf = 0;
    const base = position;
    const start = performance.now();
    const tick = (now: number) => {
      setDisplay(Math.min(base + (now - start) / 1000, duration || base));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [position, status, duration, dragFrac]);

  const frac = dragFrac ?? (duration ? display / duration : 0);

  function fracFromEvent(clientX: number): number {
    const rect = barRef.current?.getBoundingClientRect();
    if (!rect) return 0;
    return Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
  }

  function onPointerDown(e: React.PointerEvent) {
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    setDragFrac(fracFromEvent(e.clientX));
  }
  function onPointerMove(e: React.PointerEvent) {
    if (dragFrac !== null) setDragFrac(fracFromEvent(e.clientX));
  }
  function onPointerUp() {
    if (dragFrac !== null && duration) controller.seek(dragFrac * duration);
    setDragFrac(null);
  }

  const curSec = dragFrac !== null ? dragFrac * duration : display;

  const slider = (
    <div
      ref={barRef}
      role="slider"
      aria-label="Seek"
      aria-valuemin={0}
      aria-valuemax={Math.round(duration)}
      aria-valuenow={Math.round(curSec)}
      aria-valuetext={`${fmt(curSec)} of ${fmt(duration)}`}
      tabIndex={0}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      className="group relative flex h-5 cursor-pointer touch-none items-center"
    >
      <div
        className={`relative w-full overflow-hidden rounded-full bg-surface-3 transition-all ${
          bare ? "h-[3px] group-hover:h-[5px]" : "h-1"
        }`}
      >
        <div
          className="absolute inset-y-0 left-0 bg-text-tertiary/40"
          style={{ width: `${buffered * 100}%` }}
        />
        <div
          className="absolute inset-y-0 left-0 origin-left bg-accent"
          style={{ transform: `scaleX(${frac})`, width: "100%" }}
        />
      </div>
      <div
        className="absolute size-3 -translate-x-1/2 rounded-full bg-accent opacity-0 shadow transition-opacity group-hover:opacity-100"
        style={{ left: `${frac * 100}%` }}
      />
    </div>
  );

  if (bare) return slider;

  return (
    <div className="flex flex-col gap-1.5">
      {slider}
      <div className="flex justify-between text-[11px] tabular-nums text-text-tertiary">
        <span>{fmt(curSec)}</span>
        <span>{fmt(duration)}</span>
      </div>
    </div>
  );
}
