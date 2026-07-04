import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        ink: "#16213a",
        muted: "#5b6b83",
        panel: "#f8fafc",
        line: "#e4e7ec",
        civic: "#1d4ed8",
        soft: "#f3f6fb",
        navy: {
          DEFAULT: "#0b1c3d",
          deep: "#060f24",
        },
        glow: "#60a5fa",
      },
      boxShadow: {
        soft: "0 16px 40px rgba(24, 34, 48, 0.07)",
        lift: "0 24px 48px -16px rgba(13, 32, 66, 0.18)",
        ring: "inset 0 1px 0 rgba(255, 255, 255, 0.08)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "radar-ping": {
          "0%": { transform: "scale(0.6)", opacity: "0.8" },
          "100%": { transform: "scale(1.8)", opacity: "0" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.55s ease-out both",
        "radar-ping": "radar-ping 2.4s cubic-bezier(0, 0, 0.2, 1) infinite",
      },
    },
  },
  plugins: [],
};

export default config;
