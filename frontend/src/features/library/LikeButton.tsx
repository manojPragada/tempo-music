import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { Heart } from "lucide-react";
import { spring } from "@/design/motion";
import { useToast } from "@/components/toastStore";
import { libraryApi } from "./api";

export function LikeButton({
  trackId,
  liked,
  size = 20,
}: {
  trackId: string;
  liked: boolean;
  size?: number;
}) {
  const [on, setOn] = useState(liked);
  const [pending, setPending] = useState(false);
  const qc = useQueryClient();
  const show = useToast((s) => s.show);

  async function toggle() {
    if (pending) return;
    const next = !on;
    setOn(next);
    setPending(true);
    try {
      if (next) await libraryApi.setRating(trackId, 1);
      else await libraryApi.clearRating(trackId);
      void qc.invalidateQueries({ queryKey: ["library"] });
    } catch {
      setOn(!next); // rollback
      show("Couldn't update like");
    } finally {
      setPending(false);
    }
  }

  return (
    <motion.button
      onClick={toggle}
      aria-label={on ? "Unlike" : "Like"}
      aria-pressed={on}
      whileTap={{ scale: 1.25 }}
      transition={spring.bouncy}
      className={on ? "text-accent" : "text-text-secondary"}
    >
      <Heart size={size} fill={on ? "currentColor" : "none"} />
    </motion.button>
  );
}
