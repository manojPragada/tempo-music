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

  // Measure the Now Playing left-pane slot on desktop so the video fills it.
  useEffect(() => {
    if (!open || !isDesktop) {
      setRect(null);
      return;
    }
    const measure = () => {
      const el = document.getElementById("np-player-slot");
      if (el) setRect(el.getBoundingClientRect());
    };
    measure();
    const raf = requestAnimationFrame(measure);
    const timer = setInterval(measure, 500);
    window.addEventListener("resize", measure);
    return () => {
      cancelAnimationFrame(raf);
      clearInterval(timer);
      window.removeEventListener("resize", measure);
    };
  }, [open, isDesktop]);

  if (idle) return null;

  const docked = {
    top: "auto",
    bottom: "calc(var(--safe-bottom) + 136px)",
    right: "16px",
    left: "auto",
    x: 0,
    width: 200,
    height: 200,
  };
  const mobileExpanded = {
    top: "calc(var(--safe-top) + 72px)",
    left: "50%",
    x: "-50%",
    width: "min(90%, 400px)",
    height: "min(90%, 400px)",
  };
  const desktopExpanded = rect
    ? { top: rect.top, left: rect.left, right: "auto", x: 0, width: rect.width, height: rect.height }
    : mobileExpanded;

  const style = open ? (isDesktop ? desktopExpanded : mobileExpanded) : docked;

  return (
    <>
      {/* Expand control above the docked card — a real button beside the player,
          never overlaying it, so the floating player can open Now Playing. */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open now playing"
          className="absolute z-[46] flex items-center gap-1 rounded-full bg-surface-1/90 px-2.5 py-1 text-[11px] font-medium text-text-secondary shadow-lg backdrop-blur transition-colors hover:text-text"
          style={{ right: "16px", bottom: "calc(var(--safe-bottom) + 344px)" }}
        >
          <Maximize2 size={12} /> Expand
        </button>
      )}
      <motion.div
        className="absolute z-[46] overflow-hidden rounded-2xl bg-black shadow-2xl"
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
