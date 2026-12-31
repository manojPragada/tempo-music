import { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";
import { Maximize2 } from "lucide-react";
import { spring } from "@/design/motion";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";
import { useNowPlaying } from "./useNowPlaying";

/**
 * The single YouTube player. Created once and never unmounted (§10.1). It is
 * moved between a docked card (≥ 200×200) and the expanded Now Playing slot;
 * never hidden, shrunk below 200×200, or overlaid. On desktop the expanded
 * slot is measured from the Now Playing layout so the video fills the left pane.
 */
export default function PlayerHost() {
  const targetRef = useRef<HTMLDivElement>(null);
  const status = usePlayerStore((s) => s.status);
  const { open, setOpen } = useNowPlaying();
  const idle = status === "idle";
  const isDesktop = useMediaQuery("(min-width: 768px)");
  const [rect, setRect] = useState<DOMRect | null>(null);

  useEffect(() => {
    if (!idle && targetRef.current) {
      void controller.attach(targetRef.current.firstElementChild as HTMLElement);
    }
  }, [idle]);

  // Measure the Now Playing player slot so the iframe fills it exactly on both
  // mobile and desktop (left pane).
  useEffect(() => {
    if (!open) {
      setRect(null);
      return;
    }
    const measure = () => {
      const el = document.getElementById("np-player-slot");
      if (el) setRect(el.getBoundingClientRect());
    };
    measure();
    const raf = requestAnimationFrame(measure);
    // Re-measure briefly while the open transition settles, then stop; resize
    // is handled by the listener below so we don't churn the main thread.
    const timer = setInterval(measure, 250);
    const stop = setTimeout(() => clearInterval(timer), 1500);
    window.addEventListener("resize", measure);
    return () => {
      cancelAnimationFrame(raf);
      clearInterval(timer);
      clearTimeout(stop);
      window.removeEventListener("resize", measure);
    };
  }, [open]);

  if (idle) return null;

  const docked = isDesktop
    ? {
        top: "auto",
        bottom: "calc(var(--safe-bottom) + 96px)",
        left: "28px",
        right: "auto",
        x: 0,
        width: 200,
        height: 200,
      }
    : {
        top: "auto",
        bottom: "calc(var(--safe-bottom) + 136px)",
        right: "16px",
        left: "auto",
        x: 0,
        width: 200,
        height: 200,
      };
  // Fallback used only for the first frame before the slot is measured. Mobile
  // uses a square box; desktop a 16:9 pane.
  const expandedFallback = {
    top: "calc(var(--safe-top) + 64px)",
    left: "50%",
    x: "-50%",
    width: "min(92%, 440px)",
    height: isDesktop ? "min(52vw, 248px)" : "min(92vw, 440px)",
  };
  const expanded = rect
    ? { top: rect.top, left: rect.left, right: "auto", x: 0, width: rect.width, height: rect.height }
    : expandedFallback;

  const style = open ? expanded : docked;

  return (
    <>
      {/* Expand control above the docked card — a real button beside the player,
          never overlaying it, so the floating player can open Now Playing. */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open now playing"
          className="absolute z-[46] flex items-center gap-1 rounded-full bg-surface-1/90 px-2.5 py-1 text-[11px] font-medium text-text-secondary shadow-lg backdrop-blur transition-colors hover:text-text"
          style={
            isDesktop
              ? { left: "28px", bottom: "calc(var(--safe-bottom) + 304px)" }
              : { right: "16px", bottom: "calc(var(--safe-bottom) + 344px)" }
          }
        >
          <Maximize2 size={12} /> Expand
        </button>
      )}
      <motion.div
        className="player-host-frame absolute z-[46] overflow-hidden rounded-2xl bg-black shadow-[0_10px_44px_-8px_rgba(0,0,0,0.75),0_0_56px_-10px_rgba(139,92,246,0.45)]"
        animate={style}
        transition={spring.sheet}
        ref={targetRef}
      >
        {/* YT replaces this node with the iframe; it stays mounted for the app's life. */}
        <div className="size-full" />
      </motion.div>
    </>
  );
}
