import { motion } from "motion/react";
import { NavLink, Outlet, useNavigate } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Heart, Home, Library, ListMusic, LogOut, Plus, Search, Users } from "lucide-react";
import { spring } from "@/design/motion";
import { useAuth, useLogout } from "@/features/auth/useAuth";
import { libraryApi } from "@/features/library/api";
import { greeting } from "./greeting";
import { Toaster } from "@/components/toast";
import { Avatar } from "@/components/Avatar";
import PlayerHost from "@/features/player/PlayerHost";
import PlayerBar from "@/features/player/PlayerBar";
import NowPlaying from "@/features/player/NowPlaying";
import {
  useKeyboardShortcuts,
  useSessionPersistence,
  useSessionResume,
  useWakeLock,
} from "@/features/player/hooks";

const NAV: { to: string; label: string; icon: typeof Home; end?: boolean }[] = [
  { to: "/", label: "Home", icon: Home, end: true },
  { to: "/search", label: "Search", icon: Search },
  { to: "/library", label: "Library", icon: Library, end: true },
];

function sidebarLink(isActive: boolean): string {
  return `relative flex items-center gap-3 rounded-row px-4 py-2.5 text-sm font-medium transition-colors ${
    isActive ? "text-text" : "text-text-secondary hover:text-text"
  }`;
}

/** Responsive shell: desktop = sidebar + full-width content with a full-width
 * player bar at the bottom (Spotify-style); mobile = full-screen content with a
 * bottom tab bar (native-app feel). */
export default function Shell() {
  const { user } = useAuth();
  const logout = useLogout();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const name = user?.display_name ?? user?.username ?? "?";

  useSessionResume();
  useSessionPersistence();
  useWakeLock();
  useKeyboardShortcuts(() => navigate("/search"));

  const playlists = useQuery({ queryKey: ["playlists"], queryFn: libraryApi.listPlaylists });
  const createPlaylist = useMutation({
    mutationFn: (pName: string) => libraryApi.createPlaylist(pName),
    onSuccess: (p) => {
      void qc.invalidateQueries({ queryKey: ["playlists"] });
      navigate(`/playlist/${p.id}`);
    },
  });
  function newPlaylist() {
    const n = window.prompt("Playlist name");
    if (n?.trim()) createPlaylist.mutate(n.trim());
  }

  return (
    <div className="relative flex h-dvh w-full flex-col overflow-hidden bg-bg text-text">
      <div className="flex min-h-0 flex-1">
        {/* Desktop sidebar */}
        <aside className="hidden w-64 shrink-0 flex-col border-r border-hairline md:flex">
          <div className="flex items-center gap-3 px-4 pb-4 pt-6">
            <Avatar name={name} size={40} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold">{user?.display_name ?? user?.username}</p>
              <p className="text-xs text-text-tertiary">Listening on web</p>
            </div>
            <button
              onClick={() => void logout()}
              aria-label="Sign out"
              className="grid size-8 shrink-0 place-items-center rounded-full text-text-tertiary transition-colors hover:bg-surface-2 hover:text-text"
            >
              <LogOut size={16} />
            </button>
          </div>

          <nav className="flex flex-col gap-1 px-2">
            {NAV.map(({ to, label, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} className={({ isActive }) => sidebarLink(isActive)}>
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.span
                        layoutId="nav-active"
                        transition={spring.snappy}
                        className="absolute inset-0 -z-10 rounded-row bg-surface-2"
                      />
                    )}
                    <Icon size={20} />
                    {label}
                  </>
                )}
              </NavLink>
            ))}
          </nav>

          {/* Library quick access */}
          <div className="mt-4 flex min-h-0 flex-1 flex-col">
            <p className="px-5 pb-2 text-[11px] font-semibold uppercase tracking-wider text-text-tertiary">
              Library
            </p>
            <div className="flex min-h-0 flex-1 flex-col gap-0.5 overflow-y-auto px-2 pb-4">
              <NavLink to="/liked" className={({ isActive }) => sidebarLink(isActive)}>
                {({ isActive }) => (
                  <>
                    <Heart
                      size={20}
                      className={`shrink-0 ${isActive ? "fill-red-400 text-red-400" : ""}`}
                    />
                    Liked Songs
                  </>
                )}
              </NavLink>
              <NavLink to="/following" className={({ isActive }) => sidebarLink(isActive)}>
                <Users size={20} className="shrink-0" />
                Following
              </NavLink>

              <div className="mx-4 my-2 h-px bg-hairline" />

              {playlists.data?.map((p) => (
                <NavLink
                  key={p.id}
                  to={`/playlist/${p.id}`}
                  className={({ isActive }) => sidebarLink(isActive)}
                >
                  <ListMusic size={20} className="shrink-0" />
                  <span className="truncate">{p.name}</span>
                </NavLink>
              ))}

              <button
                onClick={newPlaylist}
                className="flex items-center gap-3 rounded-row px-4 py-2.5 text-left text-sm font-medium text-text-tertiary transition-colors hover:text-text"
              >
                <Plus size={20} className="shrink-0" />
                New playlist
              </button>
            </div>
          </div>
        </aside>

        {/* Main column */}
        <div className="relative flex min-w-0 flex-1 flex-col">
          <div
            className="pointer-events-none absolute -top-32 left-1/2 z-0 h-80 w-[640px] max-w-full -translate-x-1/2 rounded-full bg-accent/15 blur-[130px]"
            aria-hidden
          />
          <main
            className="relative z-10 flex-1 overflow-y-auto px-4 pb-44 md:px-8 md:pb-10"
            style={{ paddingTop: "calc(var(--safe-top) + 1.5rem)" }}
          >
            <header className="mb-6 flex items-center justify-between md:hidden">
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={spring.smooth}
              >
                <p className="text-sm text-text-secondary">{greeting()},</p>
                <h1 className="text-2xl font-bold tracking-tight">
                  {user?.display_name ?? user?.username}
                </h1>
              </motion.div>
              <button onClick={() => void logout()} aria-label="Sign out">
                <Avatar name={name} size={40} />
              </button>
            </header>

            <div className="w-full">
              <Outlet />
            </div>
          </main>
        </div>
      </div>

      {/* Full-width player bar (desktop, in flow) + mobile floating card */}
      <PlayerBar />
      <PlayerHost />
      <NowPlaying />
      <Toaster />

      {/* Mobile bottom tab bar */}
      <nav
        className="absolute inset-x-0 bottom-0 z-20 border-t border-hairline bg-bg/85 backdrop-blur md:hidden"
        style={{ paddingBottom: "var(--safe-bottom)" }}
      >
        <div className="flex justify-around">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex flex-1 flex-col items-center gap-1 py-2.5 text-[11px] transition-colors ${
                  isActive ? "text-accent" : "text-text-tertiary"
                }`
              }
            >
              <Icon size={22} />
              {label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
