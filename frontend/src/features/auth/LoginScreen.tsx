import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, useAnimationControls } from "motion/react";
import { Eye, EyeOff, Loader2, Music } from "lucide-react";
import { BRAND_NAME, BRAND_TAGLINE } from "@/design/brand";
import { spring } from "@/design/motion";
import { ApiException } from "@/services/api";
import { login, retryAfterSeconds } from "./api";

export default function LoginScreen() {
  const qc = useQueryClient();
  const controls = useAnimationControls();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lockRemaining, setLockRemaining] = useState(0);
  const userRef = useRef<HTMLInputElement>(null);

  useEffect(() => userRef.current?.focus(), []);

  // Lockout countdown tick.
  useEffect(() => {
    if (lockRemaining <= 0) return;
    const t = setInterval(() => setLockRemaining((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(t);
  }, [lockRemaining]);

  const mutation = useMutation({
    mutationFn: () => login(username, password),
    onSuccess: (user) => {
      qc.setQueryData(["auth", "me"], user);
      qc.invalidateQueries({ queryKey: ["auth", "me"] });
    },
    onError: (err) => {
      const lock = retryAfterSeconds(err);
      if (lock > 0) {
        setLockRemaining(lock);
        setError("Too many attempts. Please wait.");
      } else {
        setError(err instanceof ApiException ? err.error.message : "Something went wrong.");
      }
      setPassword("");
      void controls.start({
        x: [0, -10, 10, -8, 8, -4, 4, 0],
        transition: { duration: 0.4 },
      });
    },
  });

  const disabled = mutation.isPending || lockRemaining > 0 || !username || !password;

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (disabled) return;
    setError(null);
    mutation.mutate();
  }

  return (
    <main
      className="grid min-h-dvh place-items-center bg-bg px-6 text-text"
      style={{ paddingTop: "var(--safe-top)", paddingBottom: "var(--safe-bottom)" }}
    >
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={spring.smooth}
        className="w-full max-w-sm"
      >
        <motion.form
          animate={controls}
          onSubmit={onSubmit}
          className="flex flex-col gap-4 rounded-sheet border border-hairline bg-surface p-6"
        >
          <div className="mb-1 flex flex-col items-center gap-3 text-center">
            <span className="grid size-14 place-items-center rounded-card bg-accent text-[var(--accent-contrast)]">
              <Music size={28} />
            </span>
            <h1 className="text-2xl font-bold tracking-tight">{BRAND_NAME}</h1>
            <p className="text-sm text-text-secondary">{BRAND_TAGLINE}</p>
          </div>

          <label className="flex flex-col gap-1.5 text-sm text-text-secondary">
            Username
            <input
              ref={userRef}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="rounded-row border border-hairline bg-surface-2 px-3 py-2.5 text-text outline-none focus:border-accent"
            />
          </label>

          <label className="flex flex-col gap-1.5 text-sm text-text-secondary">
            Password
            <div className="flex items-center rounded-row border border-hairline bg-surface-2 focus-within:border-accent">
              <input
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="flex-1 bg-transparent px-3 py-2.5 text-text outline-none"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((v) => !v)}
                className="px-3 text-text-tertiary transition-colors hover:text-text"
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </label>

          <div aria-live="polite" className="min-h-[1.25rem] text-sm text-red-400">
            {lockRemaining > 0 ? `Locked — try again in ${lockRemaining}s` : error}
          </div>

          <button
            type="submit"
            disabled={disabled}
            className="flex items-center justify-center gap-2 rounded-row bg-accent px-4 py-2.5 font-semibold text-[var(--accent-contrast)] transition-opacity disabled:opacity-50"
          >
            {mutation.isPending && <Loader2 size={18} className="animate-spin" />}
            {lockRemaining > 0 ? `Wait ${lockRemaining}s` : "Sign in"}
          </button>
        </motion.form>

        <nav className="mt-6 flex justify-center gap-4 text-xs text-text-tertiary">
          <Link to="/privacy" className="hover:text-text">
            Privacy
          </Link>
          <Link to="/terms" className="hover:text-text">
            Terms
          </Link>
        </nav>
      </motion.div>
    </main>
  );
}
