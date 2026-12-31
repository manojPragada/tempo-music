// Motion tokens (§13.1). All animation values in the app come from here.
import type { Transition } from "motion/react";

export const dur = {
  instant: 0.1,
  fast: 0.16,
  base: 0.24,
  slow: 0.36,
  page: 0.42,
} as const;

export const ease = {
  out: [0.22, 1, 0.36, 1],
  inOut: [0.65, 0, 0.35, 1],
} as const;

export const spring: Record<string, Transition> = {
  snappy: { type: "spring", stiffness: 520, damping: 38, mass: 0.9 },
  smooth: { type: "spring", stiffness: 300, damping: 32 },
  sheet: { type: "spring", stiffness: 380, damping: 40 },
  bouncy: { type: "spring", stiffness: 420, damping: 22 },
};

export const stagger = { list: 0.035, grid: 0.045, maxItems: 12 } as const;
