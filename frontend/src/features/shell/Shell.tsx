import { useState } from "react";
import { motion } from "motion/react";
import { Home, Library, LogOut, Search } from "lucide-react";
import { BRAND_NAME } from "@/design/brand";
import { spring } from "@/design/motion";
import { useAuth, useLogout } from "@/features/auth/useAuth";
import SearchScreen from "@/features/search/SearchScreen";
import LibraryScreen from "@/features/library/LibraryScreen";
import { Toaster } from "@/components/toast";
import PlayerHost from "@/features/player/PlayerHost";
import MiniPlayer from "@/features/player/MiniPlayer";
import NowPlaying from "@/features/player/NowPlaying";
import {
  useKeyboardShortcuts,
  useSessionPersistence,
  useSessionResume,
} from "@/features/player/hooks";

type Tab = "home" | "search" | "library";

const TABS: { id: Tab; label: string; icon: typeof Home }[] = [
  { id: "home", label: "Home", icon: Home },
  { id: "search", label: "Search", icon: Search },
  { id: "library", label: "Library", icon: Library },
];

function greeting(): string {
  const h = new Date().getHours();
  if (h < 6) return "Good night";
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

/** Phase 2 shell: tab bar + Search screen. Home/Library are placeholders until
 * their phases; the player arrives in Phase 3. */
export default function Shell() {
  const { user } = useAuth();
  const logout = useLogout();
  const [tab, setTab] = useState<Tab>("search");

  useSessionResume();
  useSessionPersistence();
  useKeyboardShortcuts(() => setTab("search"));

  return (
    <div className="mx-auto flex min-h-dvh max-w-2xl flex-col bg-bg text-text">
      <main
        className="flex-1 px-6 pb-28"
        style={{ paddingTop: "calc(var(--safe-top) + 1.5rem)" }}
      >
        <header className="mb-5 flex items-start justify-between">
          <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={spring.smooth}>
            <p className="text-sm text-text-secondary">{greeting()},</p>
            <h1 className="text-2xl font-bold tracking-tight">
              {user?.display_name ?? user?.username}
            </h1>
          </motion.div>
          <button
            onClick={() => void logout()}
            aria-label="Sign out"
            className="flex items-center gap-2 rounded-row border border-hairline px-3 py-2 text-sm text-text-secondary transition-colors hover:text-text"
          >
            <LogOut size={16} />
          </button>
        </header>

        {tab === "search" && <SearchScreen />}
        {tab === "library" && <LibraryScreen />}
        {tab === "home" && <Placeholder tab="home" />}
      </main>

      <PlayerHost />
      <MiniPlayer />
      <NowPlaying />
      <Toaster />

      <nav
        className="fixed inset-x-0 bottom-0 z-20 border-t border-hairline bg-bg/80 backdrop-blur"
        style={{ paddingBottom: "var(--safe-bottom)" }}
      >
        <div className="mx-auto flex max-w-2xl justify-around">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`flex flex-1 flex-col items-center gap-1 py-2.5 text-[11px] transition-colors ${
                tab === id ? "text-accent" : "text-text-tertiary"
              }`}
              aria-current={tab === id}
            >
              <Icon size={22} />
              {label}
            </button>
          ))}
        </div>
      </nav>
    </div>
  );
}

function Placeholder({ tab }: { tab: Tab }) {
  return (
    <div className="flex flex-col items-center gap-2 py-20 text-center text-text-tertiary">
      <p className="text-sm">
        {BRAND_NAME} {tab} arrives in a later phase.
      </p>
    </div>
  );
}
