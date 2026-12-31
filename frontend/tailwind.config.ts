import type { Config } from "tailwindcss";

/**
 * Colors map to CSS variables defined in src/design/tokens.css so the
 * artwork-derived accent and theme can change at runtime.
 */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)",
        surface: {
          DEFAULT: "var(--surface-1)",
          2: "var(--surface-2)",
          3: "var(--surface-3)",
        },
        hairline: "var(--hairline)",
        text: {
          DEFAULT: "var(--text-1)",
          secondary: "var(--text-2)",
          tertiary: "var(--text-3)",
        },
        accent: "var(--accent)",
      },
      borderRadius: {
        row: "8px",
        card: "12px",
        sheet: "20px",
      },
      fontFamily: {
        sans: ["InterVariable", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
} satisfies Config;
