import { useEffect, useRef } from "react";
import { motion } from "motion/react";
import { spring } from "@/design/motion";
import { controller } from "./controller";
import { usePlayerStore } from "./playerStore";

/**
 * The single YouTube player. Created once and never unmounted (§10.1). It is
 * moved between a docked card (≥ 200×200, bottom-right) and the expanded
 * Now Playing slot; it is never hidden, shrunk below 200×200, or overlaid.
 */
export default function PlayerHost() {
  const targetRef = useRef<HTMLDivElement>(null);
  const status = usePlayerStore((s) => s.status);
  const open = usePlayerStore((s) => s.nowPlayingOpen);
  const idle = status === "idle";

  useEffect(() => {
    if (!idle && targetRef.current) {
      void controller.attach(targetRef.current.firstElementChild as HTMLElement);
    }
  }, [idle]);

  if (idle) return null;

  // Expanded: centered square near the top of the Now Playing sheet.
  // Docked: 200×200 card above the mini player + tab bar.
  const expanded = open;
  const style = expanded
    ? {
        top: "calc(var(--safe-top) + 72px)",
        left: "50%",
        x: "-50%",
        width: "min(88vw, 440px)",
        height: "min(88vw, 440px)",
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

  return (
    <motion.div
      className="fixed z-40 overflow-hidden rounded-card bg-black shadow-2xl"
      style={{ position: "fixed" }}
      animate={style}
      transition={spring.sheet}
      ref={targetRef}
    >
      {/* YT replaces this node with the iframe; it stays mounted for the app's life. */}
      <div className="size-full" />
    </motion.div>
  );
}
