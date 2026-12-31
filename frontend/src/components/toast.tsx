import { AnimatePresence, motion } from "motion/react";
import { spring } from "@/design/motion";
import { useToast } from "./toastStore";

export function Toaster() {
  const toasts = useToast((s) => s.toasts);
  const dismiss = useToast((s) => s.dismiss);
  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-[calc(var(--safe-bottom)+120px)] z-[60] flex flex-col items-center gap-2 px-4">
      <AnimatePresence initial={false}>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            layout
            initial={{ opacity: 0, y: 20, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.96 }}
            transition={spring.snappy}
            className="pointer-events-auto flex w-full max-w-sm items-center justify-between gap-3 rounded-card border border-hairline bg-surface-3 px-4 py-3 text-sm text-text shadow-xl"
          >
            <span className="min-w-0 flex-1 truncate">{t.message}</span>
            {t.undo && (
              <button
                onClick={() => {
                  t.undo?.();
                  dismiss(t.id);
                }}
                className="shrink-0 font-semibold text-accent"
              >
                Undo
              </button>
            )}
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
