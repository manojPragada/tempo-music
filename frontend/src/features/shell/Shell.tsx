import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { LogOut } from "lucide-react";
import { BRAND_NAME } from "@/design/brand";
import { spring } from "@/design/motion";
import { api } from "@/services/api";
import { useAuth, useLogout } from "@/features/auth/useAuth";

interface Health {
  status: string;
  version: string;
}

function greeting(): string {
  const h = new Date().getHours();
  if (h < 6) return "Good night";
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

/**
 * Placeholder authed shell for Phase 1. Later phases replace this with the tab
 * bar, player and routed screens.
 */
export default function Shell() {
  const { user } = useAuth();
  const logout = useLogout();
  const { data } = useQuery({ queryKey: ["health"], queryFn: () => api<Health>("/admin/health") });

  return (
    <main
      className="mx-auto flex min-h-dvh max-w-2xl flex-col gap-6 bg-bg px-6 py-10 text-text"
      style={{ paddingTop: "calc(var(--safe-top) + 2.5rem)" }}
    >
      <header className="flex items-start justify-between">
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={spring.smooth}
        >
          <p className="text-sm text-text-secondary">{greeting()},</p>
          <h1 className="text-[32px] font-bold tracking-tight">
            {user?.display_name ?? user?.username}
          </h1>
        </motion.div>
        <button
          onClick={() => void logout()}
          aria-label="Sign out"
          className="flex items-center gap-2 rounded-row border border-hairline px-3 py-2 text-sm text-text-secondary transition-colors hover:text-text"
        >
          <LogOut size={16} /> Sign out
        </button>
      </header>

      <section className="rounded-card border border-hairline bg-surface p-5">
        <h2 className="mb-1 text-lg font-semibold">{BRAND_NAME}</h2>
        <p className="text-sm text-text-secondary">
          You're signed in. Search, playback and your library arrive in the next phases.
        </p>
        {data && (
          <p className="mt-3 text-xs text-text-tertiary">
            Backend {data.status} · v{data.version}
          </p>
        )}
      </section>
    </main>
  );
}
