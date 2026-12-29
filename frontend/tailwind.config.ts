import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: "#1D4ED8",
        background: "#F8FAFC",
        text: "#0F172A",
        expired: "#B91C1C",
        soon: "#B45309",
        success: "#15803D",
        unknown: "#475569",
      },
    },
  },
  plugins: [],
} satisfies Config;

