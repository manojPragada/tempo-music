import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { Music } from "lucide-react";
import { BRAND_NAME, BRAND_TAGLINE } from "./design/brand";
import { spring } from "./design/motion";
import { api } from "./services/api";

interface Health {
  status: string;
  app: string;
  version: string;
  uptime_s: number;
}

export default function App() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["health"],
    queryFn: () => api<Health>("/admin/health"),
  });

  return (
    <main
      className="grid min-h-dvh place-items-center bg-bg px-6 text-text"
      style={{ paddingTop: "var(--safe-top)", paddingBottom: "var(--safe-bottom)" }}
    >
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={spring.smooth}
        className="flex flex-col items-center gap-4 text-center"
      >
        <span className="grid size-16 place-items-center rounded-card bg-accent text-[var(--accent-contrast)]">
          <Music size={32} />
        </span>
        <h1 className="text-[32px] font-bold tracking-tight">{BRAND_NAME}</h1>
        <p className="text-text-secondary">{BRAND_TAGLINE}</p>

        <div className="mt-2 rounded-card border border-hairline bg-surface px-4 py-2 text-sm">
          {isLoading && <span className="text-text-tertiary">Checking backend…</span>}
          {isError && <span className="text-red-400">Backend unreachable</span>}
          {data && (
            <span className="text-text-secondary">
              Backend <span className="text-accent">{data.status}</span> · v{data.version}
            </span>
          )}
        </div>
      </motion.div>
    </main>
  );
}
